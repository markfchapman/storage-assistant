"""Exercise scoped Assist tools locally without a model, microphone or network."""

import asyncio
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import probatio as vol
import pytest
import pytest_asyncio
from homeassistant.components import conversation
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import llm as ai
from homeassistant.helpers.chat_session import ChatSession

from custom_components.storage_assistant import ai_inventory, llm
from custom_components.storage_assistant.const import AI_PERMISSIONS, DOMAIN
from custom_components.storage_assistant.inventory import Inventory
from custom_components.storage_assistant.manager import Manager

pytestmark = pytest.mark.asyncio
AGENT = "conversation.openai_conversation"


@pytest_asyncio.fixture
async def setup(tmp_path):
    hass = HomeAssistant(str(tmp_path))
    options = {**dict.fromkeys(AI_PERMISSIONS, True), "fallback": AGENT}
    manager = Manager(AsyncMock(), None, options)
    hass.data[DOMAIN] = manager
    context = ai.LLMContext(
        platform="openai_conversation",
        context=Context(user_id="mark"),
        language="en",
        assistant="conversation",
        device_id=None,
        agent_id=AGENT,
    )
    tools = llm.async_get_tools(hass, context, ai.LLM_API_ASSIST)
    by_action = {t.action: t for t in tools.tools}

    async def call(action, ctx=context, **kwargs):
        tool = by_action[action]
        request = ai.ToolInput(tool_name=tool.name, tool_args=kwargs)
        return await tool.async_call(hass, request, ctx)

    try:
        yield hass, manager, context, call
    finally:
        await hass.async_stop()


async def test_agent_uses_display_aliases_for_current_location_and_home(setup):
    hass, manager, context, call = setup
    inv = Inventory(manager.data)
    unit = inv.add_place("Kallax", inv.add_place("Office"))
    home = inv.add_place("A1", unit)
    current = inv.add_place("C6", unit)
    inv.places[home].update(
        compartment_label="Cupboard",
        aliases=["Medical Cupboard", "Wrong spelling"],
        display_alias="Medical Cupboard",
    )
    inv.places[current].update(
        aliases=["Battery Drawer"], display_alias="Battery Drawer"
    )
    await manager.command("Store thermometer in Kallax A1", "speaker")
    await manager.command("Take thermometer to Kallax C6", "speaker")
    result = (await call("find", item="thermometer")).data["result"]
    assert "Battery Drawer (Office, Kallax, C6)" in result
    assert "usually in the Medical Cupboard (Office, Kallax, A1)" in result
    assert "Wrong spelling" not in result
    tools = llm.async_get_tools(hass, context, ai.LLM_API_ASSIST)
    assert "say the alias first" in tools.prompt


async def test_discovery_and_authorisation(setup):
    hass, manager, ctx, call = setup
    enabled = llm.async_get_tools(hass, ctx, ai.LLM_API_ASSIST)
    assert {t.permission for t in enabled.tools} == set(AI_PERMISSIONS)
    for t in enabled.tools:
        schema = vol.to_openapi(
            t.parameters,
            custom_serializer=ai.selector_serializer,
            openapi_version="3.1.0",
        )
        assert schema["type"] == "object"
        assert t.annotations.read_only == (
            t.permission in ("allow_lookup", "allow_description_search")
        )
        assert t.name.startswith("storage_assistant__") and t.integration == DOMAIN
        assert not t.annotations.open_world
    assert not llm.async_get_tools(hass, ctx, ai.LLM_API_HOME_ASSISTANT)
    for other in (
        replace(ctx, agent_id="conversation.other"),
        replace(ctx, assistant="ai_task"),
        replace(ctx, agent_id=None),
    ):
        assert not llm.async_get_tools(hass, other, ai.LLM_API_ASSIST)
        assert (await call("store", other, item="keys", location="shed")).error
    for permission in AI_PERMISSIONS:
        manager.options = {"fallback": AGENT, permission: True}
        tools = llm.async_get_tools(hass, ctx, ai.LLM_API_ASSIST)
        if permission == "allow_description_search":
            assert not tools  # Search results also disclose quantities and locations.
            continue
        assert {t.name for t in tools.tools} == {
            t.name for t in enabled.tools if t.permission == permission
        }
    manager.options = {"fallback": AGENT}
    assert not llm.async_get_tools(hass, ctx, ai.LLM_API_ASSIST)
    for t in enabled.tools:
        res = await call(t.action)
        assert res.error and "not enabled" in res.data["error"]
    assert manager.data["revision"] == 0


async def test_description_tool_permissions_and_cached_calls(setup):
    hass, manager, ctx, call = setup
    await manager.command("Store torch in Garage", "demo")
    edit = dict(item="Torch", operation="set", description="Uses AA cells.")
    manager.options = {"fallback": AGENT, "allow_descriptions": True}
    enabled = llm.async_get_tools(hass, ctx, ai.LLM_API_ASSIST)
    assert [t.action for t in enabled.tools] == ["update_description"]
    assert (await call("update_description", **edit)).data["changed"]
    before = deepcopy(manager.data)
    assert (await call("search_descriptions", query="cells")).error
    manager.options = {"fallback": AGENT, "allow_lookup": True}
    assert (await call("search_descriptions", query="cells")).error
    assert "cells" not in (await call("find", item="torch")).data["result"]
    manager.options["allow_description_search"] = True
    assert (await call("update_description", **edit)).error
    assert "Garage" in (await call("search_descriptions", query="cells")).data["result"]
    other = replace(ctx, agent_id="conversation.other")
    assert (await call("search_descriptions", other, query="cells")).error
    manager.options["allow_lookup"] = False
    assert (await call("search_descriptions", query="cells")).error
    assert manager.data == before


async def test_dictated_notes_preserve_text_and_reject_bad_writes(setup):
    _, manager, _, call = setup
    await manager.command("Store Torch in Office", "demo")
    inv = Inventory(manager.data)
    inv.item("Torch")["aliases"] = ["Flashlight"]

    async def edit(text, operation="append", item="the flashlight"):
        return await call(
            "update_description", item=item, operation=operation, description=text
        )

    note = "Fits the kitchen scales.\n" + "Use AA cells! " * 12
    added = await edit(note)
    assert added.data["changed"] and "Torch" in added.data["result"]
    assert "scales" not in str(added.data) + str(manager.data["history"])
    assert (await edit("Check the charger!")).data["changed"]
    current = Inventory(manager.data).item("Torch")
    assert current["description"] == note.strip() + "\nCheck the charger!"
    saved = deepcopy(manager.data)
    assert not (await edit("Check the charger!")).data["changed"]
    for invalid in (
        await edit("a" * 1000),
        await edit("b" * 1001, "set"),
        await edit(" \n", "set"),
        await edit("Test", "delete"),
        await edit("Test", item="Torhc"),
        await edit("Test", item="Missing"),
        await edit(123),
    ):
        assert invalid.error
    assert manager.data == saved
    assert (await edit("Model 123.", "set")).data["changed"]
    assert Inventory(manager.data).item("Torch") == {
        **current,
        "description": "Model 123.",
    }
    assert not (await edit("Model 123.", "set")).data["changed"]


async def test_description_matches_return_inventory_without_notes(setup):
    _, manager, _, call = setup
    await call(
        "store",
        item="Cells",
        quantity=4,
        consumable=True,
        location="Office",
        description="Kitchen wall scales. AA 18V. Private details.",
    )
    await call(
        "store",
        item="Adapter",
        location="Garage",
        description="For the kitchen scales\nAAA 180V. Private details.",
    )
    await call("store", item="Kitchen scales", location="Pantry")
    await call("store", item="Adapter", location="Hall", additional=True)
    before = deepcopy(manager.data)
    result = (await call("search_descriptions", query="SCALES, kitchen")).data["result"]
    assert all(
        word in result for word in ("4 Cells", "Office", "Adapter", "Garage", "Hall")
    )
    assert "Private" not in result and "Pantry" not in result
    assert result.count("Adapter") == 1
    for query in ("AA", "18 V"):
        result = (await call("search_descriptions", query=query)).data["result"]
        assert "Cells" in result and "Adapter" not in result
    assert (
        "No item"
        in (await call("search_descriptions", query="scales watch")).data["result"]
    )
    for query in ("", "----", 2, "a" * 121):
        assert (await call("search_descriptions", query=query)).error
    assert manager.data == before


async def test_store_with_description_is_atomic_and_never_replaces_notes(setup):
    _, manager, _, call = setup
    args = dict(
        item="Torch",
        location="Office",
        tags=["camping"],
        description="Uses two AA cells.",
    )
    before = deepcopy(manager.data)
    manager.options["allow_descriptions"] = False
    assert (await call("store", **args)).error
    manager.options["allow_descriptions"] = True
    for note in (" ", "a" * 1001, False):
        assert (await call("store", **{**args, "description": note})).error
    assert manager.data == before
    assert (await call("store", **args)).data["changed"]
    assert manager.data["revision"] == before["revision"] + 1
    item = Inventory(manager.data).item("Torch")
    assert item["description"] == args["description"] and item["tags"] == args["tags"]
    saved = deepcopy(manager.data)
    assert (
        await call(
            "store", item="Torch", location="Loft", additional=True, description="New"
        )
    ).error
    assert manager.data == saved


async def test_store_and_relocate(setup):
    _, manager, _, call = setup
    await manager.sync_areas({"o": ("Office", []), "g": ("Garage", [])})
    assert (
        await call(
            "create_location",
            location="Parts Rack in Office",
            rows=7,
            columns=5,
            letters_across=True,
        )
    ).data["changed"]
    assert len(manager.data["places"]) == 38
    manager.options["allow_locations"] = False
    assert (
        await call("store", item="resistors", location="Parts Rack D1", quantity=5)
    ).data["changed"]
    saved = deepcopy(manager.data)
    assert not (
        await call("store", item="resistors", location="Parts Rack D1", quantity=999)
    ).data["changed"]
    assert (await call("store", item="keys", location="drawer in Garage")).error
    assert (
        await call("move", item="resistors", mode="move", location="Unassigned")
    ).error
    assert (await call("store", item="resistors", location="E7")).data["ask_user"]
    assert saved == manager.data
    assert (await call("move", item="resistors", mode="take", location="Garage")).data[
        "changed"
    ]
    assert (
        "usually in Office, Parts Rack, D1"
        in (await call("find", item="resistors")).data["result"]
    )
    assert "back to Office" in (await call("away")).data["result"]
    assert (await call("move", item="resistors", mode="return")).data["changed"]
    assert (await call("move", item="resistors", mode="move", location="E7")).data[
        "changed"
    ]
    assert (
        await call(
            "store", item="resistors", location="B1", additional=True, quantity=4
        )
    ).data["changed"]
    assert "resistors" in (await call("contents", location="Office")).data["result"]
    assert (await call("move", item="resistors", mode="take", location="Garage")).data[
        "ask_user"
    ]
    assert (await call("set_quantity", item="resistors", quantity=14)).error
    assert (
        await call("set_quantity", item="resistors", quantity=14, location="B1")
    ).data["changed"]
    assert (
        await call(
            "move", item="resistors", mode="move", location="A1", from_location="B1"
        )
    ).data["changed"]
    result = (await call("find", item="resistors")).data["result"]
    assert (
        "14 in Office, Parts Rack, A1" in result
        and "5 in Office, Parts Rack, E7" in result
    )


async def test_manual_aliases_are_available_to_assist_without_learning(setup):
    _, manager, _, call = setup
    await manager.command("Create a 2 by 2 grid called Kallax", "setup")
    await manager.command("Store Dremmel in Kallax A1", "setup")
    manager.options.update(allow_learn=False, allow_locations=False)
    inv = Inventory(manager.data)
    for kind, identifier, alias in (
        ("places", inv.resolve("Kallax"), "Parts shelf, Tool rack"),
        ("items", inv.item_id("Dremmel"), "Mini drill, Rotary tool"),
    ):
        fields = {"kind": kind, "identifier": identifier, "alias": alias}
        await manager.edit("add_alias", fields, "panel", manager.data["revision"])
    moved = await call("move", item="Rotary tool", mode="move", location="Tool rack B2")
    assert moved.data["changed"]
    assert "Kallax, B2" in (await call("find", item="Mini drill")).data["result"]
    assert (
        "Dremmel" in (await call("contents", location="Parts shelf B2")).data["result"]
    )
    assert len(manager.data["items"]) == 1 and len(manager.data["places"]) == 5


async def test_reassign_from_catch_all_without_location_permissions(setup):
    _, manager, _, call = setup
    await manager.sync_areas({"o": ("Office", [])})
    await manager.command("Store 12 resistors in Parts rack D1 in Office", "demo")
    unit = Inventory(manager.data).resolve("Parts rack")
    await manager.edit(
        "delete",
        {"kind": "places", "identifier": unit, "confirm_contents": True},
        "panel",
        manager.data["revision"],
    )
    manager.options = {"fallback": AGENT, "allow_lookup": True, "allow_move": True}
    assert (
        "12 resistors in Catch-all"
        in (await call("find", item="resistors")).data["result"]
    )
    assert (
        await call("move", mode="move", item="resistors", location="New rack")
    ).error
    moved = await call(
        "move",
        mode="move",
        item="resistors",
        from_location="Catch all",
        location="Office",
    )
    assert moved.data["changed"]
    assert (
        "12 resistors in Office"
        in (await call("find", item="resistors")).data["result"]
    )


async def test_voice_grid_from_panel_and_spelling_variants(setup, monkeypatch):
    _, manager, _, call = setup
    await manager.sync_areas({"o": ("Office", []), "h": ("Hall", [])})
    office = Inventory(manager.data).resolve("Office")
    await manager.edit(
        "save",
        {
            "kind": "places",
            "name": "Kallax",
            "parent": office,
            "columns": 5,
            "rows": 7,
            "letters_across": True,
            "compartment_labels": {"A1": "Cupboard", "A3": "Drawer"},
        },
        "panel",
        manager.data["revision"],
    )
    manager.options = {
        "fallback": AGENT,
        "allow_lookup": True,
        "allow_add": True,
        "allow_move": True,
    }
    places = deepcopy(manager.data["places"])
    inv = Inventory(manager.data)
    a1 = inv.resolve("A1")
    room = SimpleNamespace(id="o", name="Office")
    monkeypatch.setattr(llm, "speaker_area", lambda hass, ctx: room)
    assert "Office / Kallax" in (await call("locations")).data["locations"]
    unit = await call("locations", location="Calax")
    assert unit.data["result"] == "Office, Kallax"
    assert unit.data["child_count"] == 35
    target = "Office, Kallax, Cupboard A1"
    assert target in unit.data["children"]
    assert (await call("locations", location="Calax A1")).data["exists"]
    assert target in (await call("contents", location="Calax A1")).data["result"]
    assert not manager.data["items"]
    saved = await call(
        "store", item="temperature probe", location="Calax in position A one"
    )
    assert saved.data["changed"] and target in saved.data["result"]
    assert Inventory(manager.data).item("temperature probe")["spots"] == [
        {"at": a1, "home": a1, "qty": None}
    ]
    repeated = await call("store", item="temperature probe", location="Kallax A1")
    assert not repeated.data["changed"]
    room.id, room.name = "h", "Hall"
    saved = await call("store", item="Dremmel", location="Calax A1")
    assert saved.data["changed"] and target in saved.data["result"]
    result = (await call("find", item="Dremel")).data["result"]
    assert "Dremmel" in result and target in result
    before = deepcopy(manager.data)
    assert (await call("store", item="cable", location="A1")).error
    assert (await call("store", item="cable", location="Calax A!")).data["ask_user"]
    assert (await call("store", item="cable", location="Calax A10")).error
    assert (await call("move", mode="move", item="Dremel", location="Office")).data[
        "ask_user"
    ]
    assert manager.data == before and manager.data["places"] == places
    manager.options["allow_lookup"] = False
    assert (await call("locations", location="Calax")).error


async def test_spelling_suggestions_are_never_silent_writes(setup):
    _, manager, _, call = setup
    await call("create_location", location="Workbench", rows=2, columns=2)
    await call("store", item="Dremmel", location="Workbench A1", quantity=2)
    before = deepcopy(manager.data)
    for action in ("locations", "store"):
        args = {"item": "keys"} if action == "store" else {}
        reply = await call(action, location="Workbanch B2", **args)
        assert reply.data["ask_user"] and "Workbench, B2" in reply.data["result"]
    assert (await call("set_quantity", item="Dremel", quantity=9)).error
    assert manager.data == before


async def test_write_boundaries_and_concurrent_delivery(setup):
    _, manager, _, call = setup
    await asyncio.gather(
        *(call("store", item="keys", location="drawer") for _ in range(3))
    )
    assert manager.data["revision"] == 1
    before = deepcopy(manager.data)
    for action, args in (
        ("move", dict(mode="remove", location="drawer")),
        ("move", dict(mode="move", location="shelf", quantity=4)),
        ("set_quantity", dict(quantity=0)),
        ("set_quantity", dict(quantity=-1)),
        ("set_quantity", dict(quantity=True)),
        ("set_quantity", dict(quantity=1000000000)),
        ("delete", dict(confirmed=True)),
        ("delete", {}),
        ("store", dict(location="   ")),
        ("store", dict(location="drawer", command="remove keys from drawer")),
    ):
        assert (await call(action, item="keys", **args)).error, (action, args)
    assert (await call("create_location", location="Boxes", columns=40, rows=2)).error
    assert (await call("store", item="spare", location="here")).error
    manager.options["allow_lookup"] = False
    manager.options["allow_move"] = False
    assert (await call("find", item="keys")).error
    assert (
        "drawer"
        not in (await call("store", item="keys", location="garage")).data["result"]
    )
    assert manager.data == before


@pytest_asyncio.fixture
async def correction_chat(setup):
    hass, manager, ctx, call = setup
    await manager.sync_areas({"o": ("Office", [])})
    await call(
        "create_location",
        location="Kallax in Office",
        rows=7,
        columns=5,
        letters_across=True,
    )
    await call("store", item="Dremmel", location="Kallax D1")
    manager.options["allow_locations"] = False
    chat = ChatSession(conversation_id="correction")

    async def turn(
        text, action="confirm_alias", *, context=ctx, session=chat, answer=None, **args
    ):
        message = conversation.ConversationInput(
            text=text,
            conversation_id=session.conversation_id,
            context=context.context,
            agent_id=context.agent_id,
            language="en",
            device_id=context.device_id,
            satellite_id=None,
        )
        with conversation.async_get_chat_log(hass, session, message) as log:
            reply = await call(action, context, **args)
            if reply.data.get("confirm_alias"):
                assert (await call("confirm_alias", context)).error
            log.async_add_assistant_content_without_tools(
                conversation.AssistantContent(
                    agent_id=AGENT, content=answer or reply.data.get("result", "Sorry.")
                )
            )
            return reply

    return turn


async def test_confirm_alias_and_resume_in_chat(setup, correction_chat):
    _, manager, _, call = setup
    turn = correction_chat
    before = deepcopy(manager.data)
    offer = await turn(
        "Store temperature probe in Calax A one",
        "store",
        item="temperature probe",
        location="Calax A1",
    )
    assert offer.data["confirm_alias"] and not offer.data["changed"]
    assert "Kallax" in offer.data["result"] and "Calax" in offer.data["result"]
    assert manager.data == before
    result = await turn("Yes, please!")
    assert (
        result.data["alias_saved"]
        and "Stored temperature probe in Office, Kallax, A1" in result.data["result"]
    )
    inv = Inventory(manager.data)
    assert manager.data["revision"] == before["revision"] + 1
    assert inv.places[inv.resolve("Kallax")]["aliases"] == ["Calax"]
    assert not inv.places[inv.resolve("A1")]["aliases"]
    assert inv.places.keys() == before["places"].keys()
    assert (await turn("yes")).error
    repeat = await turn("What's in Calax B2?", "contents", location="Calax B2")
    assert "Kallax, B2" in repeat.data["result"] and not repeat.data.get("ask_user")
    assert (await turn("Find Dremel", "find", item="Dremel")).data["confirm_alias"]
    reply = await turn("yes")
    assert reply.data["alias_saved"] and "D1" in reply.data["result"]
    assert Inventory(manager.data).item("Dremmel")["aliases"] == ["Dremel"]
    moved = await turn(
        "Move Dremel to Calax A1",
        "move",
        mode="move",
        item="Dremel",
        location="Calax A1",
    )
    assert moved.data["changed"] and not moved.data["ask_user"]
    assert len(manager.data["items"]) == 2
    assert (await call("confirm_alias", confirmed=True)).error
    assert (await call("confirm_alias")).error


async def test_chat_uses_real_transcription_if_the_agent_corrected_it(
    setup, correction_chat
):
    _, manager, _, _ = setup
    turn = correction_chat
    question = await turn("Find Dremel", "find", item="Dremmel")
    assert question.data["confirm_alias"] and "Dremel" in question.data["result"]
    assert (await turn("yes")).data["alias_saved"]
    question = await turn("What's in Calax A1?", "contents", location="Kallax A1")
    assert question.data["confirm_alias"] and "Calax" in question.data["result"]
    assert (await turn("yes")).data["alias_saved"]
    inv = Inventory(manager.data)
    assert inv.places[inv.resolve("Kallax")]["aliases"] == ["Calax"]
    assert inv.item("Dremmel")["aliases"] == ["Dremel"]


async def test_chat_permissions_are_rechecked_when_confirming(setup, correction_chat):
    _, manager, _, _ = setup
    turn = correction_chat
    before = deepcopy(manager.data)
    assert (
        await turn(
            "Store probe in Calax A1", "store", item="probe", location="Calax A1"
        )
    ).data["confirm_alias"]
    manager.options["allow_add"] = False
    assert (await turn("yes")).error
    assert manager.data == before
    assert (await turn("Find Dremel", "find", item="Dremel")).data["confirm_alias"]
    manager.options["allow_lookup"] = False
    assert (await turn("yes")).error
    assert manager.data == before
    manager.options.update(allow_learn=False, allow_lookup=True)
    assert not (await turn("Find Dremel", "find", item="Dremel")).data.get(
        "confirm_alias"
    )
    assert manager.data == before


async def test_chat_alias_boundaries(setup, correction_chat, monkeypatch):
    _, manager, ctx, call = setup
    monkeypatch.setattr(llm, "speaker_area", lambda hass, context: None)
    turn = correction_chat
    before = deepcopy(manager.data)

    async def offer(**kwargs):
        reply = await turn("Find Dremel", "find", item="Dremel", **kwargs)
        assert reply.data["confirm_alias"]

    await offer()
    assert not (await turn("No")).data["changed"]
    assert (await turn("yes")).error
    await offer()
    assert (await turn("yes", session=ChatSession(conversation_id="other"))).error
    assert (await turn("yes", context=replace(ctx, device_id="other"))).error
    await offer()
    assert (
        await turn("yes", context=replace(ctx, context=Context(user_id="someone_else")))
    ).error
    await offer(answer="Shall I switch on the light?")
    assert (await turn("yes")).error
    await offer()
    await turn("What is in Office?", "contents", location="Office")
    assert (await turn("yes")).error
    await offer()
    assert (await turn("yes and delete everything")).error
    assert not (await turn("Find something else", "find", item="Dremel")).data.get(
        "confirm_alias"
    )
    await offer()
    manager.options["allow_learn"] = False
    assert (await turn("yes")).error
    manager.options["allow_learn"] = True
    await offer()
    expires = ai_inventory.monotonic() + 121
    monkeypatch.setattr(ai_inventory, "monotonic", lambda: expires)
    assert (await turn("yes")).error
    assert manager.data == before
    await offer()
    await call("store", item="keys", location="Kallax A2")
    assert (await turn("yes")).error
    assert not Inventory(manager.data).item("Dremmel")["aliases"]


async def test_deletion_needs_the_next_real_user_turn(setup, monkeypatch):
    hass, manager, ctx, call = setup
    await call("store", item="keys", location="drawer")
    await call("store", item="keys", location="shed", additional=True)
    await call("store", item="batteries", location="garage")
    session = ChatSession(conversation_id="c1")

    async def turn(text, item="keys", context=ctx, chat=session):
        message = conversation.ConversationInput(
            text=text,
            conversation_id=chat.conversation_id,
            context=context.context,
            agent_id=context.agent_id,
            language="en",
            device_id=context.device_id,
            satellite_id=None,
        )
        with conversation.async_get_chat_log(hass, chat, message) as log:
            result = await call("delete", context, item=item)
            if result.data.get("ask_user"):
                repeated = await call("delete", context, item=item)
                assert repeated.data["ask_user"] and not repeated.data["changed"]
                log.async_add_assistant_content_without_tools(
                    conversation.AssistantContent(
                        agent_id=AGENT, content=result.data["result"]
                    )
                )
                assert log.continue_conversation
            return result

    ask = "Delete keys"
    confirm = "Confirm delete keys"
    assert (await turn(confirm)).error
    result = await turn(ask)
    assert "all 2 locations" in result.data["result"]
    assert (await turn(confirm, chat=ChatSession(conversation_id="other"))).error
    assert (
        await turn(
            confirm, context=replace(ctx, context=Context(user_id="someone_else"))
        )
    ).error
    await turn(ask)
    assert (await turn(confirm, context=replace(ctx, device_id="other_speaker"))).error
    await turn(ask)
    assert "cancelled" in (await turn("cancel")).data["result"]
    assert (await turn(confirm)).error
    await turn(ask)
    assert (await turn("Confirm delete batteries", item="batteries")).error
    await turn(ask)
    assert not (await turn("yes")).data["changed"]
    now = ai_inventory.monotonic()
    monkeypatch.setattr(ai_inventory, "monotonic", lambda: now + 121)
    assert (await turn(confirm)).error
    await turn(ask)
    await call("set_quantity", item="batteries", quantity=6)
    assert (await turn(confirm)).error
    assert len(manager.data["items"]) == 2
    await turn(ask)
    result = await turn("Confirm delete keys.")
    assert result.data["changed"] and len(manager.data["items"]) == 1
    assert Inventory(manager.data).item("batteries")["spots"][0]["qty"] == 6
    assert (await turn(confirm)).error


async def test_adjustments_are_deltas_scoped_to_quantity_permission(setup):
    hass, manager, ctx, call = setup
    await manager.command("Store a drill in Office", "s")
    saved = await call(
        "store", item="AA batteries", quantity=8, location="Office", consumable=True
    )
    assert saved.data["changed"]
    manager.options = {"fallback": AGENT, "allow_quantity": True}
    tools = llm.async_get_tools(hass, ctx, ai.LLM_API_ASSIST)
    assert {t.action for t in tools.tools} == {"set_quantity", "adjust_stock"}
    assert "adjust_stock" in tools.prompt

    async def adjust(op="use", count=2, item="AA batteries", **kwargs):
        return await call(
            "adjust_stock", item=item, operation=op, quantity=count, **kwargs
        )

    before = deepcopy(manager.data)
    for count in (0, True, 1.5, -1, 9, 1000000000):
        assert (await adjust(count=count)).error
    assert (await adjust("restock", 999999999)).error
    assert (await adjust("delete")).error
    assert (await adjust(item="drill")).error
    assert (await adjust(item="AAA batteries")).error
    assert (await adjust(item="missing")).error
    assert (await adjust(location="Garage")).data["ask_user"]
    assert (await call("low_stock")).error
    assert manager.data == before

    result = await adjust()
    assert result.data["changed"] and "6 left" in result.data["result"]
    zero = await adjust(count=6)
    assert zero.data["changed"] and "Out of stock" in zero.data["result"]
    manager.options = {"fallback": AGENT, "allow_lookup": True}
    assert (await adjust("restock", 5)).error
    assert "0 AA batteries" in (await call("low_stock")).data["result"]
    assert (
        "out of AA batteries"
        in (await call("find", item="AA batteries")).data["result"]
    )
    manager.options["allow_quantity"] = True
    bought = await adjust("restock", 12)
    assert bought.data["changed"] and "12 left" in bought.data["result"]
    assert "No tracked items" in (await call("low_stock")).data["result"]
    assert manager.data["places"] == before["places"]
    assert manager.data["items"].keys() == before["items"].keys()


async def test_adjustments_choose_location_and_do_not_repeat_within_turn(
    setup, monkeypatch
):
    _, manager, _, call = setup
    await manager.command("Store 5 AA batteries in Kallax A1 as a consumable", "s")
    await manager.command("Also store 3 AA batteries in Kallax B1", "s")
    before = deepcopy(manager.data)
    args = {"item": "AA batteries", "quantity": 2, "operation": "use"}
    for op in ("use", "restock"):
        result = await call("adjust_stock", **{**args, "operation": op})
        assert (
            result.data["ask_user"]
            and "A1" in result.data["result"]
            and "B1" in result.data["result"]
        )
    manager.options["allow_lookup"] = False
    prompt = await call("adjust_stock", **args)
    assert prompt.data["ask_user"] and "A1" not in prompt.data["result"]
    assert manager.data == before
    turn = SimpleNamespace(conversation="chat", current=1)
    monkeypatch.setattr(llm, "current_turn", lambda _: turn)
    a, b = await asyncio.gather(
        call("adjust_stock", location="Kallax A1", **args),
        call("adjust_stock", location="A1", **args),
    )
    assert a.data == b.data and a.data["changed"]
    assert manager.data["revision"] == before["revision"] + 1
    assert (await call("adjust_stock", location="B1", **args)).data["changed"]
    turn.current = 2
    assert (await call("adjust_stock", location="A1", **args)).data["changed"]
    assert [
        p["qty"] for p in Inventory(manager.data).item("AA batteries")["spots"]
    ] == [1, 1]
    turn.current = 3
    results = await asyncio.gather(
        *[
            call("adjust_stock", location="B1", **{**args, "operation": "restock"})
            for _ in range(3)
        ]
    )
    assert all(r.data["changed"] for r in results)
    assert [
        p["qty"] for p in Inventory(manager.data).item("AA batteries")["spots"]
    ] == [1, 3]


async def test_tagged_tool_reads_only_the_requested_group_with_lookup_permission(setup):
    _, manager, _, call = setup
    await manager.command("Store 4 batteries in Desk as a consumable", "demo")
    await manager.command("Store Tent in Loft", "demo")
    await manager.command("Store Camping mug in Shed", "demo")
    inv = Inventory(manager.data)
    inv.item("batteries")["tags"] = ["Camping", "Prepping"]
    inv.item("Tent")["tags"] = ["camping"]
    before = deepcopy(manager.data)
    manager.options = {"fallback": AGENT, "allow_lookup": True}
    reply = (await call("tagged", tag=" CAMPING ")).data["result"]
    assert "4 batteries" in reply and "Desk" in reply
    assert "Tent" in reply and "Loft" in reply
    assert "Shed" not in reply
    assert "Tent" not in (await call("tagged", tag="prepping")).data["result"]
    assert (await call("tagged", tag="")).error
    manager.options["allow_lookup"] = False
    assert (await call("tagged", tag="Camping")).error
    assert manager.data == before


async def test_voice_tags_are_scoped_idempotent_and_keep_unrelated_details(setup):
    hass, manager, ctx, call = setup
    await manager.command("Store Torch in Garage", "demo")
    await manager.command("Also store Torch in Office", "demo")
    await manager.command("Store 6 batteries in Desk as a consumable", "demo")
    torch = Inventory(manager.data).item("Torch")
    torch.update(aliases=["Flashlight"], tags=["Emergency"])
    before = deepcopy(manager.data)
    manager.options = {"fallback": AGENT, "allow_tags": True}
    tools = llm.async_get_tools(hass, ctx, ai.LLM_API_ASSIST)
    assert [t.action for t in tools.tools] == ["update_tags"]
    assert (
        tools.tools[0].annotations.idempotent
        and not tools.tools[0].annotations.read_only
    )
    assert "storage_assistant__update_tags" in tools.prompt
    assert (await call("tagged", tag="Camping")).error
    assert (await call("delete", item="Torch")).error

    async def edit(op, tags, item="the torch"):
        return await call("update_tags", operation=op, item=item, tags=tags)

    added = await edit("add", ["camping", "prepping"])
    assert added.data["changed"] and "camping and prepping" in added.data["result"]
    assert "Garage" not in added.data["result"]
    assert manager.data["revision"] == before["revision"] + 1
    assert Inventory(manager.data).item("Torch") == {
        **torch,
        "tags": ["Emergency", "camping", "prepping"],
    }
    assert manager.store.async_save.call_args.args[0] == manager.data
    assert manager.data["history"][0]["text"] == added.data["result"]
    saved = deepcopy(manager.data)
    assert not (await edit("add", ["Camping", " PREPPING "])).data["changed"]
    assert not (await edit("remove", ["camp"])).data["changed"]
    assert manager.data == saved

    removed = await edit("remove", ["CAMPING"], item="flashlight")
    assert removed.data["changed"] and "camping" in removed.data["result"]
    assert Inventory(manager.data).item("Torch") == {
        **torch,
        "tags": ["Emergency", "prepping"],
    }
    assert manager.data["places"] == before["places"]
    assert (await edit("add", ["First  Aid", "First aid"], "batteries")).data["changed"]
    assert Inventory(manager.data).item("batteries") == {
        **Inventory(before).item("batteries"),
        "tags": ["First Aid"],
    }
    manager.options["allow_lookup"] = True
    assert "Office" in (await call("tagged", tag="prepping")).data["result"]
    assert "No items" in (await call("tagged", tag="camping")).data["result"]
    manager.options["allow_tags"] = False
    saved = deepcopy(manager.data)
    assert (await edit("remove", ["prepping"])).error
    assert manager.data == saved


async def test_tag_tool_rejects_unsafe_or_invalid_changes_atomically(setup):
    _, manager, _, call = setup
    await manager.command("Store Torch in Office", "demo")
    before = deepcopy(manager.data)
    args = {"item": "Torch", "operation": "add", "tags": ["Camping"]}
    for invalid in (
        {"item": "Torhc"},
        {"item": "Unknown"},
        {"tags": "camping"},
        {"tags": []},
        {"tags": ["camping", "  "]},
        {"tags": ["camping", 42]},
        {"tags": ["camping", "x" * 61]},
        {"tags": ["camping,prepping"]},
        {"tags": [str(n) for n in range(33)]},
        {"operation": "replace"},
        {"operation": "delete"},
        {"quantity": 5},
        {"location": "Office"},
    ):
        assert (await call("update_tags", **{**args, **invalid})).error, invalid
        assert manager.data == before
    full = [str(n) for n in range(32)]
    assert (await call("update_tags", **{**args, "tags": full})).data["changed"]
    saved = deepcopy(manager.data)
    assert (await call("update_tags", **args)).error
    assert manager.data == saved
    result = await call("update_tags", item="Torch", operation="remove", tags=full)
    assert result.data["changed"]
    assert Inventory(manager.data).item("Torch")["tags"] == []


async def test_store_and_tag_is_one_permission_checked_change(setup):
    hass, manager, ctx, call = setup
    await manager.command(
        "Create a grid called Kallax five wide and seven deep", "demo"
    )
    before = deepcopy(manager.data)
    manager.options = {"fallback": AGENT, "allow_add": True}
    args = {
        "item": "the torch",
        "location": "Kallax A1",
        "tags": ["camping", "prepping"],
    }
    denied = await call("store", **args)
    assert denied.error and "Change item tags" in denied.data["error"]
    manager.options = {"fallback": AGENT, "allow_tags": True}
    assert (await call("store", **args)).error
    manager.options["allow_add"] = True
    enabled = llm.async_get_tools(hass, ctx, ai.LLM_API_ASSIST)
    assert "store once with tags" in enabled.prompt
    for invalid in (
        [],
        ["camping", ""],
        ["x" * 61],
        [True],
        "camping",
        ["camping,travel"],
    ):
        assert (await call("store", **{**args, "tags": invalid})).error
    assert (await call("store", **{**args, "location": "Missing cupboard"})).error
    assert manager.data == before
    result = await call("store", **args)
    assert result.data["changed"] and not result.data["ask_user"]
    assert (
        "Kallax, A1" in result.data["result"]
        and "camping and prepping" in result.data["result"]
    )
    assert manager.data["revision"] == before["revision"] + 1
    assert manager.data["places"] == before["places"]
    assert manager.data["history"][0]["text"] == result.data["result"]
    item = Inventory(manager.data).item("torch")
    assert item["tags"] == args["tags"] and len(item["spots"]) == 1
    assert not (await call("store", **args)).data["changed"]
    assert (await call("store", **{**args, "tags": ["Camping", "Winter"]})).data[
        "changed"
    ]
    assert Inventory(manager.data).item("torch") == {
        **item,
        "tags": ["camping", "prepping", "Winter"],
    }


async def test_store_tag_followups_for_supplies_and_moves(setup):
    _, manager, _, call = setup
    await manager.sync_areas(
        {"h": ("Hall", []), "o": ("Office", []), "g": ("Garage", [])}
    )
    args = {
        "item": "Batteries",
        "location": "Hall",
        "consumable": True,
        "tags": ["First Aid"],
    }
    before = deepcopy(manager.data)
    prompt = await call("store", **args)
    assert prompt.data["ask_user"] and before == manager.data
    assert (await call("store", **args, quantity=6)).data["changed"]
    second = {"item": "Batteries", "location": "Office", "tags": ["Camping"]}
    before = deepcopy(manager.data)
    assert (await call("store", **second)).data["ask_user"]
    assert manager.data == before
    assert (await call("move", mode="take", **second)).error
    manager.options["allow_tags"] = False
    assert (await call("move", mode="move", **second)).error
    manager.options["allow_tags"] = True
    assert manager.data == before
    assert (await call("move", mode="move", **second)).data["changed"]
    assert (
        await call(
            "store",
            item="Batteries",
            additional=True,
            quantity=2,
            location="Garage",
            tags=["Travel"],
        )
    ).data["changed"]
    item = Inventory(manager.data).item("Batteries")
    assert item["tags"] == ["First Aid", "Camping", "Travel"]
    assert [s["qty"] for s in item["spots"]] == [6, 2]


async def test_store_description_correction_rechecks_permission(setup, correction_chat):
    _, manager, _, _ = setup
    before = deepcopy(manager.data)
    args = dict(item="Torch", location="Calax A1", description="Uses two AA cells.")
    text = "Store the torch in Calax A1 with the description uses two AA cells"
    incomplete = await correction_chat(
        text, "store", item="Torch", location="Kallax A1"
    )
    assert incomplete.error and "description" in incomplete.data["error"]
    malformed = await correction_chat(
        text,
        "store",
        item="Torch",
        location="Kallax A1 with the description uses two AA cells",
    )
    assert malformed.error
    assert manager.data == before
    assert (await correction_chat(text, "store", **args)).data["confirm_alias"]
    manager.options["allow_descriptions"] = False
    assert (await correction_chat("yes")).error
    assert manager.data == before
    manager.options["allow_descriptions"] = True
    assert (await correction_chat(text, "store", **args)).data["confirm_alias"]
    result = await correction_chat("yes")
    assert result.data["alias_saved"] and result.data["changed"]
    assert Inventory(manager.data).item("Torch")["description"] == args["description"]
    assert manager.data["revision"] == before["revision"] + 1


async def test_store_tag_correction_retains_request_and_rechecks_permission(
    setup, correction_chat
):
    _, manager, _, _ = setup
    turn = correction_chat
    before = deepcopy(manager.data)
    args = {"item": "Torch", "location": "Calax A1", "tags": ["camping", "prepping"]}
    text = "Store the torch in Calax A1 and tag it as camping and prepping"
    offer = await turn(text, "store", **args)
    assert (
        offer.data["confirm_alias"] and "camping and prepping" in offer.data["result"]
    )
    manager.options["allow_tags"] = False
    assert (await turn("yes")).error
    assert manager.data == before
    manager.options["allow_tags"] = True
    assert (await turn(text, "store", **args)).data["confirm_alias"]
    result = await turn("yes")
    assert result.data["alias_saved"] and result.data["changed"]
    inv = Inventory(manager.data)
    assert inv.item("Torch")["tags"] == args["tags"]
    assert inv.item("Torch")["spots"][0]["at"] == inv.resolve("Kallax A1")
    assert manager.data["revision"] == before["revision"] + 1


async def test_combined_request_cannot_be_split_or_mistaken_for_a_location(
    setup, correction_chat
):
    _, manager, _, _ = setup
    manager.options.update(allow_learn=False, allow_locations=True)
    before = deepcopy(manager.data)
    text = "Store Dremmel in Kallax A1 and tag it as camping and prepping"
    assert (
        await correction_chat(text, "store", item="Dremmel", location="Kallax A1")
    ).error
    assert (
        await correction_chat(
            text, "update_tags", item="Dremmel", operation="add", tags=["camping"]
        )
    ).error
    assert (
        await correction_chat(
            text, "store", item="Dremmel", location="Kallax A1 and tag it as camping"
        )
    ).error
    assert manager.data == before


async def test_store_many_chat_requires_a_single_complete_call(setup, correction_chat):
    hass, manager, ctx, _ = setup
    enabled = llm.async_get_tools(hass, ctx, ai.LLM_API_ASSIST)
    assert "storage_assistant__store_many" in enabled.prompt
    text = "Store the torch, tent pegs and camping stove in Kallax A1 and tag them all as camping"
    items = [{"item": "torch"}, {"item": "tent pegs"}, {"item": "camping stove"}]
    args = {"location": "Kallax A1", "tags": ["camping"]}
    before = deepcopy(manager.data)
    for action, fields in (
        ("store", {"item": "torch", **args}),
        ("store", {"item": "torch, tent pegs and camping stove", **args}),
        ("store_many", {"items": items, "location": "Kallax A1"}),
        ("store_many", {"items": items[:2], **args}),
        ("update_tags", {"item": "Dremmel", "operation": "add", "tags": ["camping"]}),
    ):
        assert (await correction_chat(text, action, **fields)).error
    assert manager.data == before
    result = await correction_chat(text, "store_many", items=items, **args)
    assert not result.error and result.data["changed"] and not result.data["ask_user"]
    assert (
        "Office, Kallax, A1" in result.data["result"]
        and "camping" in result.data["result"]
    )
    assert manager.data["revision"] == before["revision"] + 1
    assert manager.data["places"] == before["places"]
    inv = Inventory(manager.data)
    for row in items:
        item = inv.item(row["item"])
        assert item["tags"] == ["camping"] and item["spots"][0][
            "at"
        ] == inv.lookup_place("Kallax A1")
    assert not (await correction_chat(text, "store_many", items=items, **args)).data[
        "changed"
    ]


async def test_store_many_permissions_and_invalid_entries_are_atomic(setup):
    _, manager, _, call = setup
    await manager.sync_areas({"o": ("Office", [])})
    manager.options = {"fallback": AGENT, "allow_add": True}
    before = deepcopy(manager.data)
    items = [
        {"item": "tools"},
        {"item": "batteries", "quantity": 4, "consumable": True},
    ]
    assert (
        await call("store_many", items=items, location="Office", tags=["camping"])
    ).error
    assert (await call("store_many", items=items, location="Missing shelf")).error
    for row in (
        {"item": "  "},
        {"item": "Tool"},
        {"item": "book", "mode": "take"},
        {"item": "book", "quantity": True},
        {"item": "book", "quantity": 0},
        {"item": "book", "from_location": "Office"},
        {"item": "book", "tags": ["camping"]},
        {"item": "book and tag them all as camping"},
        {"item": "book", "location": "shed"},
    ):
        assert (
            await call("store_many", items=[items[0], row], location="Office")
        ).error, row
    for invalid in (
        [],
        items[:1],
        [{"item": str(i)} for i in range(21)],
        ["tent", "torch"],
    ):
        assert (await call("store_many", items=invalid, location="Office")).error
    manager.options["allow_add"] = False
    assert (await call("store_many", items=items, location="Office")).error
    assert manager.data == before
    manager.options["allow_add"] = True
    assert (await call("store_many", items=items, location="Office")).data["changed"]
    inv = Inventory(manager.data)
    assert (
        inv.item("batteries")["consumable"]
        and inv.item("batteries")["spots"][0]["qty"] == 4
    )


async def test_store_many_questions_and_move_permission(setup):
    _, manager, _, call = setup
    await manager.sync_areas(
        {"o": ("Office", []), "g": ("Garage", []), "k": ("Kitchen", [])}
    )
    await call("store", item="torch", location="Garage", tags=["Safety"])
    await call("store", item="torch", location="Office", additional=True)
    manager.options.update(allow_lookup=False, allow_move=False, allow_locations=False)
    before = deepcopy(manager.data)
    torch = {"item": "torch"}
    supply = {"item": "batteries", "consumable": True}
    args = {
        "items": [{"item": "tent"}, torch, supply],
        "location": "Kitchen",
        "tags": ["camping", "outdoors"],
    }
    result = await call("store_many", **args)
    assert result.data["ask_user"] and "torch" in result.data["result"]
    assert "Garage" not in result.data["result"] and "Move" not in result.data["result"]
    torch["mode"] = "move"
    assert (await call("store_many", **args)).error
    manager.options["allow_move"] = True
    result = await call("store_many", **args)
    assert (
        result.data["ask_user"]
        and "torch" in result.data["result"]
        and "Garage" not in result.data["result"]
    )
    torch.update(from_location="Garage", quantity=3)
    assert (await call("store_many", **args)).error
    del torch["quantity"]
    question = await call("store_many", **args)
    assert question.data["ask_user"] and "batteries" in question.data["result"]
    assert manager.data == before
    supply["quantity"] = 4
    assert (await call("store_many", **args)).data["changed"]
    inv = Inventory(manager.data)
    assert inv.item("torch")["tags"] == ["Safety", "camping", "outdoors"]
    assert {inv.say(s["at"]) for s in inv.item("torch")["spots"]} == {
        "Office",
        "Kitchen",
    }
    assert manager.data["revision"] == before["revision"] + 1
    manager.options["allow_move"] = False
    items = [{"item": "tent", "mode": "add"}, {"item": "pegs", "quantity": 8}]
    assert (await call("store_many", items=items, location="Garage")).data["changed"]
    assert len(Inventory(manager.data).item("tent")["spots"]) == 2


async def test_store_many_correction_preserves_list_and_checks_permissions(
    setup, correction_chat
):
    _, manager, _, _ = setup
    text = "Store torch and tent pegs in Calax A1 and tag them both as camping"
    args = {
        "items": [{"item": "torch"}, {"item": "tent pegs"}],
        "location": "Calax A1",
        "tags": ["camping"],
    }
    original = deepcopy(manager.data)
    question = await correction_chat(text, "store_many", **args)
    assert (
        question.data["confirm_alias"]
        and "torch and tent pegs" in question.data["result"]
    )
    manager.options["allow_add"] = False
    assert (await correction_chat("yes")).error
    assert manager.data == original
    manager.options["allow_add"] = True
    assert (await correction_chat(text, "store_many", **args)).data["confirm_alias"]
    result = await correction_chat("yes")
    assert result.data["alias_saved"] and result.data["changed"]
    inv = Inventory(manager.data)
    for title in ("torch", "tent pegs"):
        assert inv.item(title)["tags"] == ["camping"]
        assert inv.item(title)["spots"][0]["at"] == inv.lookup_place("Kallax A1")
