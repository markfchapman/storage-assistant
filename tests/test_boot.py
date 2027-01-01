"""Start HA in a throwaway config without opening an HTTP listener."""

import asyncio
import inspect
import shutil
from copy import deepcopy
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import probatio as vol
import pytest
import yaml
from aiohttp.test_utils import make_mocked_request
from homeassistant import bootstrap, loader
from homeassistant.components import conversation, frontend, llm
from homeassistant.components.http import HomeAssistantHTTP
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm as llm_helpers
from homeassistant.helpers.template import Template
from homeassistant.setup import async_setup_component

from custom_components.storage_assistant import websocket
from custom_components.storage_assistant.config_flow import schema
from custom_components.storage_assistant.const import VERSION
from custom_components.storage_assistant.dashboard import websocket_stock
from custom_components.storage_assistant.stock_alerts import shopping_entity


@pytest.mark.asyncio
async def test_config_flow_and_agent(tmp_path, monkeypatch):
    # Load just our frontend and conversation dependencies. No device discovery,
    # microphone or background default integrations in this test.
    monkeypatch.setattr(
        bootstrap,
        "DEFAULT_INTEGRATIONS",
        {"frontend", "conversation", "brands", "network"},
    )
    monkeypatch.setattr(HomeAssistantHTTP, "async_bind", AsyncMock())
    monkeypatch.setattr(HomeAssistantHTTP, "start", AsyncMock())
    shutil.copytree(
        Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components"
    )
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    try:
        assert await bootstrap.async_from_config_dict(
            {
                "homeassistant": {
                    "name": "Test",
                    "country": "GB",
                    "time_zone": "Europe/London",
                }
            },
            hass,
        )
        assert await async_setup_component(hass, "conversation", {})
        rooms = ar.async_get(hass)
        office = rooms.async_create("Office", aliases={"Study"})
        flow = hass.config_entries.flow
        form = await flow.async_init("storage_assistant", context={"source": "user"})
        assert form["type"] == "form", form
        created = await flow.async_configure(
            form["flow_id"],
            user_input={
                "fallback": "conversation.home_assistant",
                "allow_lookup": False,
            },
        )
        assert created["type"] == "create_entry", created
        entry = created["result"]
        assert entry.options["allow_tags"] is False
        assert entry.options["allow_descriptions"] is False
        assert entry.options["allow_description_search"] is False
        await hass.async_block_till_done()
        assert entry.state.value == "loaded", entry.reason

        # A cold phone scan must reach HA's existing administrator-only panel.
        assert hass.data[frontend.DATA_PANELS]["storage-assistant"].require_admin
        room_id = next(iter(entry.runtime_data.data["places"]))
        router = hass.http.app.router
        target = await router.resolve(
            make_mocked_request("GET", f"/storage-assistant/contents/{room_id}")
        )
        assert isinstance(target.route.resource, frontend.IndexView)
        for name in (
            "panel.js",
            "labels.js",
            "uqr.js",
            "consumables-card.yaml",
            "consumables-card.js",
        ):
            asset = await router.resolve(
                make_mocked_request("GET", f"/storage_assistant_assets/{name}")
            )
            assert asset.http_exception is None
            assert not isinstance(asset.route.resource, frontend.IndexView)

        async def speak(text, session=None):
            return await conversation.async_converse(
                hass,
                text,
                session,
                Context(),
                language="en",
                agent_id="conversation.storage_assistant",
                device_id="speaker",
            )

        assert (
            "D1"
            in (await speak("Store resistors in Kallax drawer D1")).response.speech[
                "plain"
            ]["speech"]
        )
        question = await speak("Store resistors in drawer D2")
        assert question.continue_conversation
        assert (
            "D2"
            in (await speak("add", question.conversation_id)).response.speech["plain"][
                "speech"
            ]
        )

        # Exercise an actual registry, including async updates and a reload.
        def linked(manager):
            return {
                p["area_id"]: p["name"]
                for p in manager.data["places"].values()
                if p.get("area_id")
            }

        assert linked(entry.runtime_data)[office.id] == "Office"
        await speak("Store keys in top drawer in the study")
        assert (
            "Office, top drawer"
            in (await speak("Find keys")).response.speech["plain"]["speech"]
        )

        # The satellite can inherit its device's room or override the device.
        room2 = rooms.async_create("Studio")
        devices = dr.async_get(hass)
        device = devices.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={("storage_assistant", "test_voice")},
        )
        devices.async_update_device(device.id, area_id=office.id)
        entities = er.async_get(hass)
        satellite = entities.async_get_or_create(
            "assist_satellite",
            "storage_assistant",
            "test_satellite",
            device_id=device.id,
        )
        await hass.async_block_till_done()

        async def voice(text, device_id=None, satellite_id=None):
            result = await conversation.async_converse(
                hass,
                text,
                None,
                Context(),
                language="en",
                agent_id="conversation.storage_assistant",
                device_id=device_id,
                satellite_id=satellite_id,
            )
            return result.response.speech["plain"]["speech"]

        assert "Office" in await voice("Create a 2 by 2 Kallax unit", device.id)
        assert "Office" in await voice(
            "Store fuses in Kallax A1", satellite_id=satellite.entity_id
        )
        entities.async_update_entity(
            satellite.entity_id, name="Studio voice", area_id=room2.id
        )
        assert "Studio" in await voice(
            "Store LEDs in Kallax A1", device.id, satellite.entity_id
        )
        assert "Office" in await voice(
            "Store cable in Kallax A1 in the study", device.id, satellite.entity_id
        )
        assert "Office" in await voice("Find fuses", device.id, satellite.entity_id)
        assert "Studio" in await voice("Find LEDs", device.id)

        garage = rooms.async_create("Garage")
        rooms.async_update(office.id, name="Workshop")
        await hass.async_block_till_done()
        assert linked(entry.runtime_data)[garage.id] == "Garage"
        assert (
            "Workshop, top drawer"
            in (await speak("Find keys")).response.speech["plain"]["speech"]
        )
        rooms.async_delete(garage.id)
        await hass.async_block_till_done()
        assert garage.id not in linked(entry.runtime_data)
        assert schema(hass, entry.options)({}) == dict(entry.options)
        fallback = await speak("Turn on the missing light")
        assert fallback.response.speech
        opt = await hass.config_entries.options.async_init(entry.entry_id)
        assert opt["type"] == "form"
        for shared in (True, False):
            if not shared:
                opt = await hass.config_entries.options.async_init(entry.entry_id)
            saved = await hass.config_entries.options.async_configure(
                opt["flow_id"],
                user_input={
                    **entry.options,
                    "allow_household_scans": shared,
                    "allow_tags": shared,
                },
            )
            assert saved["type"] == "create_entry", saved
            await hass.async_block_till_done()
            assert (
                hass.data[frontend.DATA_PANELS]["storage-assistant"].require_admin
                is not shared
            )
            assert entry.runtime_data.options["allow_household_scans"] is shared
            assert entry.runtime_data.options["allow_tags"] is shared
        # Check the tool platform is discovered by Home Assistant, not just importable.
        manager = entry.runtime_data
        old = manager.options
        manager.options = {"allow_lookup": True, "fallback": "conversation.test"}
        tools = await llm.async_get_tools(
            hass,
            llm_helpers.LLMContext(
                platform="openai_conversation",
                context=Context(),
                language="en",
                assistant="conversation",
                device_id=None,
                agent_id="conversation.test",
            ),
            llm_helpers.LLM_API_ASSIST,
        )
        assert any(t.name == "storage_assistant__find" for t in tools.tools)

        # Exercise the same Device control API used by OpenAI Conversation.
        manager.options = {
            "fallback": "conversation.test",
            "allow_add": True,
            "allow_locations": True,
        }
        ai_context = llm_helpers.LLMContext(
            platform="openai_conversation",
            context=Context(),
            language="en",
            assistant="conversation",
            device_id=device.id,
            agent_id="conversation.test",
        )
        api = await llm_helpers.async_get_api(
            hass, llm_helpers.LLM_API_ASSIST, ai_context
        )
        names = {t.name for t in api.tools if t.name.startswith("storage_assistant__")}
        assert names == {
            "storage_assistant__store",
            "storage_assistant__store_many",
            "storage_assistant__create_location",
        }
        call = llm_helpers.ToolInput(
            tool_name="storage_assistant__store",
            tool_args={
                "item": "soldering tips",
                "location": "Kallax B2",
                "quantity": 7,
            },
        )
        saved = await api.async_call_tool(call)
        assert not saved.error and saved.data["changed"], saved
        assert "Workshop" in saved.data["result"]
        manager.options["allow_add"] = False
        assert (await api.async_call_tool(call)).error

        # Use the same Device control interface as the selected OpenAI agent.
        manager.options = {"fallback": "conversation.test", "allow_tags": True}
        api = await llm_helpers.async_get_api(
            hass, llm_helpers.LLM_API_ASSIST, ai_context
        )
        assert [
            t.name for t in api.tools if t.name.startswith("storage_assistant__")
        ] == ["storage_assistant__update_tags"]

        async def change_tags(operation, tags):
            return await api.async_call_tool(
                llm_helpers.ToolInput(
                    tool_name="storage_assistant__update_tags",
                    tool_args={
                        "item": "soldering tips",
                        "operation": operation,
                        "tags": tags,
                    },
                )
            )

        assert (await change_tags("add", ["camping", "prepping"])).data["changed"]
        assert (await change_tags("remove", ["camping"])).data["changed"]
        manager.options["allow_tags"] = False
        assert (await change_tags("remove", ["prepping"])).error

        manager.options.update(
            allow_lookup=True, allow_description_search=True, allow_descriptions=True
        )
        api = await llm_helpers.async_get_api(
            hass, llm_helpers.LLM_API_ASSIST, ai_context
        )
        edit = llm_helpers.ToolInput(
            tool_name="storage_assistant__update_description",
            tool_args={
                "item": "soldering tips",
                "operation": "append",
                "description": "For the temperature controlled iron.",
            },
        )
        assert (await api.async_call_tool(edit)).data["changed"]
        search = llm_helpers.ToolInput(
            tool_name="storage_assistant__search_descriptions",
            tool_args={"query": "temperature iron"},
        )
        found = (await api.async_call_tool(search)).data["result"]
        assert "soldering tips" in found and "Workshop" in found
        assert "controlled" not in found
        manager.options.update(allow_descriptions=False, allow_description_search=False)
        assert (await api.async_call_tool(edit)).error
        assert (await api.async_call_tool(search)).error

        # A voice device in Workshop can use the existing cabinet even with
        # location creation disabled. Studio has its own similarly named unit.
        manager.options = {
            "fallback": "conversation.test",
            "allow_lookup": True,
            "allow_add": True,
        }
        api = await llm_helpers.async_get_api(
            hass, llm_helpers.LLM_API_ASSIST, ai_context
        )
        places = deepcopy(manager.data["places"])
        target = await api.async_call_tool(
            llm_helpers.ToolInput(
                tool_name="storage_assistant__locations",
                tool_args={"location": "Calax A1"},
            )
        )
        assert (
            target.data["exists"]
            and target.data["result"] == "Workshop, Kallax unit, A1"
        )
        added = await api.async_call_tool(
            llm_helpers.ToolInput(
                tool_name="storage_assistant__store",
                tool_args={
                    "item": "temperature probe",
                    "location": "Calax in position A one",
                },
            )
        )
        assert added.data["changed"] and target.data["result"] in added.data["result"]
        # The existing store tool supports an atomic placement with tags. Recheck
        # permissions even for a tool cached when the conversation began.
        combined = llm_helpers.ToolInput(
            tool_name="storage_assistant__store",
            tool_args={
                "item": "torch",
                "location": "Kallax A1",
                "tags": ["camping", "prepping"],
            },
        )
        previous = manager.data["revision"]
        assert (await api.async_call_tool(combined)).error
        assert manager.data["revision"] == previous
        manager.options["allow_tags"] = True
        result = await api.async_call_tool(combined)
        assert result.data["changed"] and not result.data["ask_user"]
        assert "Workshop, Kallax unit, A1" in result.data["result"]
        assert "camping and prepping" in result.data["result"]
        assert manager.data["revision"] == previous + 1
        group = llm_helpers.ToolInput(
            tool_name="storage_assistant__store_many",
            tool_args={
                "items": [
                    {"item": "torch"},
                    {"item": "tent pegs"},
                    {"item": "camping stove"},
                ],
                "location": "Kallax A1",
                "tags": ["camping"],
            },
        )
        result = await api.async_call_tool(group)
        assert (
            result.data["changed"]
            and "Workshop, Kallax unit, A1" in result.data["result"]
        )
        assert manager.data["revision"] == previous + 2
        assert manager.data["places"] == places
        manager.options = old
        assert await hass.config_entries.async_reload(entry.entry_id)
        assert (
            "7 soldering tips"
            in (await speak("Find soldering tips")).response.speech["plain"]["speech"]
        )
        assert (
            "soldering tips"
            in (await speak("List items tagged prepping")).response.speech["plain"][
                "speech"
            ]
        )
        camping = (await speak("List items tagged camping")).response.speech["plain"][
            "speech"
        ]
        assert "torch" in camping and "Workshop, Kallax unit, A1" in camping
        assert "tent pegs" in camping and "camping stove" in camping
        assert "soldering tips" not in camping
        result = (await speak("Find resistors")).response.speech["plain"]["speech"]
        assert "D1" in result and "D2" in result
        assert (
            "Workshop" in (await speak("Find keys")).response.speech["plain"]["speech"]
        )
        rooms.async_delete(office.id)
        await hass.async_block_till_done()
        assert office.id not in linked(entry.runtime_data)
        assert (
            "Workshop, top drawer"
            in (await speak("Find keys")).response.speech["plain"]["speech"]
        )
        await check_consumables(hass, entry, ai_context)
        await check_consumable_sensors(hass, entry)
        await check_dashboard_adjustments(hass, entry)
        unloaded = entry.runtime_data
        assert await hass.config_entries.async_unload(entry.entry_id)
        revision = unloaded.data["revision"]
        rooms.async_create("Hall")
        await hass.async_block_till_done()
        assert unloaded.data["revision"] == revision
    finally:
        await hass.async_stop()


async def check_consumables(hass, entry, context):
    """Exercise the real HA tool API, sensor and built-in Shopping List."""
    manager = entry.runtime_data
    sensor = "sensor.storage_assistant_low_stock"
    assert hass.states.is_state(sensor, "0")
    assert shopping_entity(hass) is None
    pid = next(iter(manager.data["places"]))
    fields = dict(
        kind="items",
        name="AA batteries",
        consumable=True,
        minimum=2,
        spots=[{"at": pid, "home": pid, "qty": 5}],
    )
    await manager.edit("save", fields, "panel", manager.data["revision"])
    manager.options = {
        "fallback": context.agent_id,
        "allow_quantity": True,
        "allow_lookup": True,
    }
    api = await llm_helpers.async_get_api(hass, llm_helpers.LLM_API_ASSIST, context)

    async def adjust(operation, quantity):
        result = await api.async_call_tool(
            llm_helpers.ToolInput(
                tool_name="storage_assistant__adjust_stock",
                tool_args={
                    "operation": operation,
                    "quantity": quantity,
                    "item": "AA batteries",
                },
            )
        )
        assert not result.error and result.data["changed"], result
        await hass.async_block_till_done()

    await adjust("use", 5)
    assert hass.states.is_state(sensor, "1")
    assert "batteries" not in str(hass.states.get(sensor).attributes)
    await adjust("restock", 8)
    points = next(iter(manager.data["stock_history"].values()))
    assert [p[1:] for p in points[-2:]] == [[0, "use"], [8, "restock"]]
    assert hass.states.is_state(sensor, "0")
    flow = hass.config_entries.flow
    form = await flow.async_init("shopping_list", context={"source": "user"})
    shopping = await flow.async_configure(form["flow_id"], user_input={})
    assert shopping["type"] == "create_entry"
    await hass.async_block_till_done()
    entity = shopping_entity(hass)
    assert entity and hass.states.is_state(entity, "0")
    await adjust("use", 6)
    assert hass.states.is_state(entity, "0")
    iid = next(
        k for k, v in manager.data["items"].items() if v["name"] == "AA batteries"
    )
    fields.update(
        identifier=iid,
        shopping=True,
        notify=True,
        spots=manager.data["items"][iid]["spots"],
    )
    notifications = []
    hass.bus.async_listen(
        "call_service",
        lambda event: (
            notifications.append(event.data)
            if event.data["domain"] == "persistent_notification"
            else None
        ),
    )
    await manager.edit("save", fields, "panel", manager.data["revision"])
    await hass.async_block_till_done()
    assert hass.states.is_state(entity, "1")
    assert notifications[-1]["service"] == "create"
    await adjust("use", 2)
    assert hass.states.is_state(entity, "1")
    await adjust("restock", 4)
    assert notifications[-1]["service"] == "dismiss"
    assert hass.states.is_state(entity, "1")
    await adjust("use", 3)
    assert hass.states.is_state(entity, "1")  # Original entry is still pending
    response = await hass.services.async_call(
        "todo", "get_items", {"entity_id": entity}, blocking=True, return_response=True
    )
    assert [r["summary"] for r in response[entity]["items"]] == ["AA batteries"]
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": entity, "item": "AA batteries", "status": "completed"},
        blocking=True,
    )
    await adjust("use", 1)
    assert hass.states.is_state(entity, "0")  # Still low, respect the check mark
    await adjust("restock", 6)
    await adjust("use", 4)
    assert hass.states.is_state(entity, "1")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.is_state(sensor, "1")
    assert hass.states.is_state(entity, "1")
    assert not manager.listeners
    assert entry.runtime_data.data["items"][iid]["spots"][0]["qty"] == 2
    assert entry.runtime_data.data["stock_history"] == manager.data["stock_history"]


async def check_consumable_sensors(hass, entry):
    """Load the shipped card and exercise inventory changes on a running HA core."""
    card = yaml.safe_load(
        (
            Path(__file__).parents[1]
            / "custom_components/storage_assistant/consumables-readonly.yaml"
        ).read_text(encoding="utf-8")
    )
    assert card["type"] == "markdown"
    template = Template(card["content"], hass)
    registry = er.async_get(hass)
    aggregate = "sensor.storage_assistant_low_stock"
    batteries = "sensor.storage_assistant_aa_batteries"

    def registered():
        return [
            entity
            for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            if entity.domain == "sensor" and entity.entity_id != aggregate
        ]

    async def expose(enabled):
        flow = hass.config_entries.options
        form = await flow.async_init(entry.entry_id)
        result = await flow.async_configure(
            form["flow_id"], user_input={**entry.options, "expose_consumables": enabled}
        )
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        assert entry.state.value == "loaded", entry.reason

    assert not entry.options["expose_consumables"]
    assert not registered() and hass.states.get(batteries) is None
    assert "No consumables" in template.async_render()
    await expose(True)
    manager = entry.runtime_data
    assert [entity.entity_id for entity in registered()] == [batteries]
    assert hass.states.is_state(batteries, "2")
    attrs = hass.states.get(batteries).attributes
    assert attrs["item_name"] == "AA batteries"
    assert attrs["reorder_level"] == 2 and attrs["low_stock"] is True
    assert not set(attrs).intersection(
        {"photo", "spots", "locations", "aliases", "shopping", "notify"}
    )
    assert "AA batteries" in template.async_render()
    assert "resistors" not in template.async_render()

    async def say(text):
        reply = await manager.command(text, "stock")
        assert not reply.follow_up, reply.text
        await hass.async_block_till_done()

    await say("I bought three AA batteries")
    assert hass.states.is_state(batteries, "5")
    assert hass.states.get(batteries).attributes["low_stock"] is False
    await say("Store 4 tea bags in Pantry as a consumable")
    tea = "sensor.storage_assistant_tea_bags"
    assert hass.states.is_state(tea, "4")
    assert hass.states.get(tea).attributes["reorder_level"] == 0
    await say("Also store 2 tea bags in Cupboard")
    assert hass.states.is_state(tea, "6")
    await say("I used four tea bags from Pantry")
    assert hass.states.is_state(tea, "2")
    await say("I used two tea bags from Cupboard")
    assert hass.states.is_state(tea, "0")
    page = template.async_render()
    assert page.index("tea bags") < page.index("AA batteries")
    assert "<strong>Out</strong>" in page and "OK" in page
    assert "Cupboard" not in page and "Pantry" not in page
    assert len(registered()) == 2

    iid = next(k for k, v in manager.data["items"].items() if v["name"] == "tea bags")
    uid = registry.async_get(tea).unique_id

    async def save(**settings):
        item = manager.data["items"][iid]
        fields = {
            "kind": "items",
            "identifier": iid,
            "name": item["name"],
            "spots": item["spots"],
            **settings,
        }
        await manager.edit("save", fields, "stock", manager.data["revision"])
        await hass.async_block_till_done()

    await save(name="Tea & coffee <bags>", unit="packs", minimum=7)
    assert registry.async_get(tea).unique_id == uid
    attrs = hass.states.get(tea).attributes
    assert attrs["unit_of_measurement"] == "packs" and attrs["reorder_level"] == 7
    assert attrs["friendly_name"] == "Storage Assistant Tea & coffee <bags>"
    page = template.async_render()
    assert (
        "Tea &amp; coffee &lt;bags&gt;" in page
        and "(packs)" in page
        and ">7</td>" in page
    )
    assert "<bags>" not in page
    await save(spots=[dict(s, qty=3) for s in manager.data["items"][iid]["spots"]])
    assert hass.states.is_state(tea, "6")
    assert "<strong>Low</strong>" in template.async_render()
    await save(minimum=5, unit="")
    assert hass.states.get(tea).attributes["low_stock"] is False
    assert "packs" not in template.async_render()
    await save(consumable=False)
    assert registry.async_get(tea) is None and hass.states.get(tea) is None
    await say("Undo that")
    assert next(e for e in registered() if e.unique_id == uid)
    await manager.edit(
        "delete",
        {"kind": "items", "identifier": iid},
        "stock",
        manager.data["revision"],
    )
    await hass.async_block_till_done()
    assert [entity.entity_id for entity in registered()] == [batteries]
    assert "Tea &amp;" not in template.async_render()
    await expose(False)
    assert not registered() and hass.states.get(batteries) is None
    assert hass.states.is_state(aggregate, "0")
    assert "No consumables" in template.async_render()
    assert not manager.listeners
    await expose(True)
    assert hass.states.is_state(batteries, "5")
    assert len(registered()) == 1
    assert "AA batteries" in template.async_render()


async def check_dashboard_adjustments(hass, entry):
    """Dashboard permissions, exact location selection, serialization and undo."""
    assert (
        f"/storage_assistant_assets/consumables-card.js?v={VERSION}"
        in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls
    )
    config = yaml.safe_load(
        (
            Path(__file__).parents[1]
            / "custom_components/storage_assistant/consumables-card.yaml"
        ).read_text(encoding="utf-8")
    )
    assert config["type"] == "custom:storage-assistant-consumables"
    manager = entry.runtime_data
    admin = Mock(id="stock-admin", is_admin=True, is_active=True)
    request = {
        "id": 1,
        "type": "storage_assistant/stock",
        "entity_id": "sensor.storage_assistant_aa_batteries",
        "operation": "use",
    }
    with pytest.raises(Unauthorized):
        websocket_stock(hass, Mock(user=Mock(is_admin=False, is_active=True)), request)
    with pytest.raises(Unauthorized):
        await inspect.unwrap(websocket_stock)(
            hass, Mock(user=Mock(is_admin=True, is_active=False)), request
        )
    for extra in (
        {"operation": "delete"},
        {"quantity": 2},
        {"text": "Undo"},
        {"location_id": "bad"},
    ):
        with pytest.raises(vol.Invalid):
            websocket_stock._ws_schema({**request, **extra})

    async def change(**fields):
        msg = websocket_stock._ws_schema({**request, **fields})
        conn = Mock(user=admin)
        await inspect.unwrap(websocket_stock)(hass, conn, msg)
        if conn.send_error.called:
            return {"error": conn.send_error.call_args.args[-1]}
        return conn.send_result.call_args.args[1]

    before = deepcopy(manager.data)
    assert "error" in await change(entity_id="sensor.storage_assistant_low_stock")
    assert "error" in await change(location_id="0" * 32)
    assert manager.data == before
    assert await change() == {"total": 4}
    assert hass.states.is_state(request["entity_id"], "4")
    assert await change(operation="restock") == {"total": 5}
    points = next(iter(manager.data["stock_history"].values()))
    assert [p[1:] for p in points[-2:]] == [[4, "use"], [5, "restock"]]
    await manager.command("Undo that", "dashboard", ("panel", admin.id))
    assert next(iter(manager.data["stock_history"].values())) == points[:-1]
    assert hass.states.is_state(request["entity_id"], "4")
    await manager.command("Check out three AA batteries", "voice")
    assert hass.states.is_state(request["entity_id"], "1")
    revision = manager.data["revision"]
    delivered = await asyncio.gather(change(), change())
    assert sum(result == {"total": 0} for result in delivered) == 1
    assert sum("error" in result for result in delivered) == 1
    assert manager.data["revision"] == revision + 1
    assert hass.states.get(request["entity_id"]).attributes["low_stock"] is True
    assert await change(operation="restock") == {"total": 1}
    await manager.command("Also store 3 AA batteries in Toolbox", "voice")
    before = deepcopy(manager.data)
    choices = await change()
    assert set(choices) == {"locations"} and len(choices["locations"]) == 2
    assert all(
        set(location) == {"id", "name", "qty"} for location in choices["locations"]
    )
    assert await change(operation="restock") == choices
    assert manager.data == before
    toolbox = next(loc for loc in choices["locations"] if loc["name"] == "Toolbox")
    # An edit from the Items page updates the same sensor and location as the card.
    panel_request = websocket._ws_schema(
        {
            "type": "storage_assistant/panel",
            "id": 2,
            "action": "adjust_stock",
            "revision": manager.data["revision"],
            "fields": {
                "kind": "items",
                "identifier": next(
                    i
                    for i, item in manager.data["items"].items()
                    if item["name"] == "AA batteries"
                ),
                "location_id": toolbox["id"],
                "operation": "use",
            },
        }
    )
    conn = Mock(user=admin)
    await inspect.unwrap(websocket)(hass, conn, panel_request)
    conn.send_error.assert_not_called()
    assert "stock_history" not in conn.send_result.call_args.args[1]["inventory"]
    iid = panel_request["fields"]["identifier"]
    points = manager.data["stock_history"][iid]
    assert points[-1][1:] == [3, "use"]
    await inspect.unwrap(websocket)(
        hass, conn, websocket._ws_schema({**panel_request, "action": "stock_history"})
    )
    assert conn.send_result.call_args.args[1] == {"points": points}
    await inspect.unwrap(websocket)(
        hass, conn, websocket._ws_schema({**panel_request, "action": "export"})
    )
    assert (
        conn.send_result.call_args.args[1]["snapshot"]["stock_history"][iid] == points
    )
    assert hass.states.is_state(request["entity_id"], "3")
    assert await change(location_id=toolbox["id"], operation="restock") == {"total": 4}
    assert await change(location_id=toolbox["id"]) == {"total": 3}
    assert (
        "2 AA batteries"
        in (
            await manager.command(
                "How many AA batteries do I have in Toolbox?", "voice"
            )
        ).text
    )
    series = deepcopy(manager.data["stock_history"])
    await manager.command("Move AA batteries from Toolbox to Sideboard", "voice")
    assert manager.data["stock_history"] == series
    assert "error" in await change(location_id=toolbox["id"])
    assert hass.states.is_state(request["entity_id"], "3")
    manager.options = {**manager.options, "expose_consumables": False}
    assert "error" in await change()
    assert hass.states.is_state(request["entity_id"], "3")
    await hass.async_block_till_done()
