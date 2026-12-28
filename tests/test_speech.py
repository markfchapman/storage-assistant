"""Exercise the English conversation across several calls, including failures."""

import asyncio
from copy import deepcopy

import pytest

from custom_components.storage_assistant.inventory import Inventory, Problem
from custom_components.storage_assistant.manager import Manager


class MemoryStore:
    data = None

    async def async_save(self, data):
        await asyncio.sleep(0)
        self.data = deepcopy(data)


@pytest.fixture
def manager():
    return Manager(MemoryStore(), None)


@pytest.fixture
def say(manager):
    async def send(text, origin="kitchen"):
        return await manager.command(text, origin)

    return send


pytestmark = pytest.mark.asyncio


async def test_original_commands(manager, say):
    assert "A1" in (await say("Store Hard Drives, Ikea Kallax cupboard A1")).text
    await say("Store Resistors Ikea Kalax drawer d one")
    assert "IKEA Kallax, drawer D1" in (await say("Find resistors")).text
    assert "cupboard A1" in (await say("Where did I put my hard drive?")).text
    assert len(manager.data["places"]) == 3
    assert "Hard Drives and Resistors" in (await say("What's in the Kallax?")).text
    assert "already" in (await say("Store resistors in D 1")).text
    assert "Resistors" in (await say("What is in D one")).text


async def test_multiple_locations(manager, say):
    await say("Store resistors in Kallax drawer D1")
    before = deepcopy(manager.data)
    assert (await say("Store resistors in Kallax drawer D2")).follow_up
    assert (await say("not sure")).follow_up
    assert manager.data == before
    await say("add another")
    assert len(Inventory(manager.data).item("resistors")["spots"]) == 2
    assert (await say("Store resistors in Kallax drawer D3")).follow_up
    assert (await say("move")).follow_up
    assert (await say("office")).follow_up
    assert not (await say("from D1")).follow_up
    result = (await say("Find resistors")).text
    assert "D1" not in result and "D3" in result and "D2" in result
    await say("Remove resistors from D2")
    assert "D2" not in (await say("Find resistors")).text
    await say("move all resistors to the blue box")
    assert "blue box" in (await say("find resistors")).text


async def test_temporary(say, manager):
    await say("Store the multimeter in the red toolbox in the garage")
    await say("I've taken the multimeter into the office")
    where = (await say("Find multimeter")).text
    assert "office" in where and "usually in garage, red toolbox" in where
    assert "multimeter" in (await say("What have I got that needs putting away?")).text
    await say("Move the red toolbox to the shed")
    assert "shed" in (await say("find multimeter")).text
    await say("I've put the multimeter back")
    assert "office" not in (await say("find multimeter")).text
    assert "Everything" in (await say("What needs putting away?")).text
    await say("Move multimeter to workshop")
    await say("Take multimeter to the kitchen")
    await say("Put it back")
    assert "workshop" in (await say("find multimeter")).text
    assert "Moved" in (await say("When did I last move the multimeter?")).text


async def test_tidy(say, manager):
    assert (await say("Let's organise the office")).follow_up
    assert "D1" in (await say("Kallax drawer D1")).text
    assert (await say("resistors, capacitors, transistors and some red LEDs")).follow_up
    assert (await say("yes, some jumper wires")).follow_up
    assert "D2" in (await say("next drawer, D2")).text
    assert (await say("Arduino boards and Raspberry Pis")).follow_up
    end = await say("Finished")
    assert not end.follow_up and "7 items across 2 locations" in end.text
    assert "office, IKEA Kallax, drawer D1" in (await say("Find red LEDs")).text
    assert "office, IKEA Kallax, drawer D2" in (await say("Find Arduino boards")).text
    assert len(manager.data["items"]) == 7
    assert await say("turn on the lights") is None


async def test_batch_resumes_after_question(say, manager):
    await say("Store batteries in the lounge")
    await say("Start tidying in the shed")
    reply = await say("screws, batteries and drill bits")
    assert "Move or add" in reply.text
    assert len(manager.data["items"]) == 2
    await say("add")
    assert "drill bits" in (await say("What's in the shed")).text
    assert "3 items" in (await say("done")).text


async def test_counted_and_unknown(say, manager):
    await say("I've put twelve AA batteries in the kitchen drawer")
    assert "8" in (await say("I've used four AA batteries from the kitchen")).text
    assert "8" in (await say("How many AA batteries do I have?")).text
    await say("Also store AA batteries in the office")
    assert "unknown" in (await say("How many AA batteries do I have?")).text
    before = deepcopy(manager.data)
    assert "Only 8" in (await say("Use nine AA batteries from the kitchen drawer")).text
    assert manager.data == before
    await say("Use eight AA batteries from the kitchen drawer")
    assert "kitchen" not in (await say("find AA batteries")).text


async def test_isolation_cancellation_expiry(say, manager):
    await say("Store screws in the shed")
    await say("Store screws in the loft")
    assert await say("move", "phone") is None
    await say("cancel")
    assert len(manager.data["places"]) == 1
    await say("Store screws in the loft")
    manager.sessions["kitchen"].expires = 0
    assert await say("add") is None
    await say("Store screws in the loft")
    await say("Store glue in the garage", "phone")
    assert "changed" in (await say("move")).text
    assert "shed" in (await say("find screws")).text


async def test_nested_ambiguous_and_aliases(say, manager):
    await say("Create a storage location called top drawer in the office")
    await say("Create location top drawer in the garage")
    assert (await say("Store keys in top drawer")).follow_up
    await say("office top drawer")
    inv = Inventory(manager.data)
    assert "office" in (await say("find keys")).text
    iid = inv.item_id("keys")
    await manager.edit(
        "save",
        {
            "kind": "items",
            "identifier": iid,
            "name": "keys",
            "aliases": ["spares"],
            "spots": inv.items[iid]["spots"],
        },
        "panel",
        manager.data["revision"],
    )
    assert "office" in (await say("Find spares")).text
    before = deepcopy(manager.data)
    await say("Move office to office top drawer")
    assert manager.data == before
    with pytest.raises(Problem):
        await manager.edit(
            "delete",
            {"kind": "places", "identifier": inv.resolve("office")},
            "panel",
            manager.data["revision"],
        )


async def test_grid_and_manual_edit(manager, say):
    await manager.edit(
        "save",
        {"kind": "places", "name": "Kallax", "rows": 4, "columns": 4},
        "panel",
        0,
    )
    await say("Store resistors in Kallax drawer D1")
    assert len(manager.data["places"]) == 17
    assert "D1" in (await say("Find resistors")).text
    with pytest.raises(Problem):
        await manager.edit("save", {"kind": "places", "name": "desk"}, "panel", 0)


async def test_undo_persistence_and_concurrency(say, manager):
    await asyncio.gather(
        say("Store hammer in shed"), say("Store drill in shed", "other")
    )
    assert len(manager.data["items"]) == 2
    assert "no recent" in (await say("undo that")).text
    await say("Undo that", "other")
    restored = Manager(manager.store, manager.store.data)
    assert len(restored.data["items"]) == 1
    assert "shed" in (await restored.command("Find hammer", "new")).text


async def test_failed_save_does_not_publish(say, manager):
    async def fail(data):
        raise OSError("no space")

    manager.store.async_save = fail
    with pytest.raises(OSError):
        await say("Store spanners in shed")
    assert not manager.data["items"] and not manager.data["places"]


@pytest.mark.parametrize(
    "phrase",
    [
        "turn off the lights",
        "add eggs to my shopping list",
        "what's on TV",
        "take a photo",
        "put on some music",
        "what time is it",
    ],
)
async def test_non_storage_falls_through(phrase, say):
    assert await say(phrase) is None


async def test_usual_home_and_correction(say, manager):
    await say("Store soldering iron in Kallax drawer D four")
    await say("No, I said B four")
    answer = await say("Where does the soldering iron belong?")
    assert "drawer B4" in answer.text and "D4" not in answer.text
    await say("Take soldering iron into the lounge")
    await say("I meant the workshop")
    assert "workshop" in (await say("Find soldering iron")).text
    assert (
        "drawer B4" in (await say("What's the usual home for the soldering iron")).text
    )
    await say("Also call soldering iron the hot iron")
    assert "workshop" in (await say("Find hot iron")).text
    await say("Also call Kallax office shelves")
    await say("Put soldering iron back")
    assert "soldering iron" in (await say("What's in office shelves")).text


async def test_here_and_sibling(say, manager):
    await manager.command("Store boots here", "phone", area="Porch")
    assert "Porch" in (await say("find boots")).text
    await say("Store resistors in Kallax drawer D1")
    await say("Store resistors in drawer D2")
    await say("add")
    assert "resistors" in (await say("What's in Kallax drawer D2")).text
    await say("Store tape in Zone One")
    assert "Zone One" in (await say("find tape")).text


async def test_areas_adopt_only_matching_roots_and_keep_local_data(manager, say):
    await say("Store 12 resistors in drawer D1 in office")
    await say("Also store 3 resistors in drawer D1 in garage")
    inv = Inventory(manager.data)
    office = inv.resolve("office")
    spots = deepcopy(inv.item("resistors")["spots"])
    inv.edit("places", office, "office", ["Den"], photo="data:image/jpeg;base64,YQ==")
    # A nested place with the same name as a new room remains separate.
    inner = inv.add_place("Workshop", office)
    areas = {"o": ("Office", ["Study"]), "w": ("Workshop", [])}
    await manager.sync_areas(areas)
    inv = Inventory(manager.data)
    assert inv.resolve("study") == inv.resolve("den") == office
    assert inv.places[office]["photo"] == "data:image/jpeg;base64,YQ=="
    assert inv.places[inner]["parent"] == office
    assert "area_id" not in inv.places[inner]
    assert inv.item("resistors")["spots"] == spots
    assert inv.resolve("D1 in the study") != inv.resolve("D1 in garage")
    assert "include the room" in (await say("What's in D1?")).text
    assert "resistors" in (await say("What's in the study?")).text
    before = deepcopy(manager.data)
    await manager.sync_areas(areas)
    assert manager.data == before
    await manager.sync_areas({"o": ("The Library", ["Reading room"])})
    inv = Inventory(manager.data)
    assert inv.resolve("the library") == inv.resolve("Reading room") == office
    assert inv.resolve("Den") == office
    assert not inv.place_matches("Study")
    where = (await say("Find resistors")).text
    assert "12 in The Library, drawer D1" in where and "3 in garage" in where
    assert len(inv.places) == 5


async def test_room_protection_and_detached_home(manager, say):
    await manager.sync_areas({"a": ("Kitchen", []), "b": ("Office", [])})
    await say("Store keys in Kitchen")
    await say("Take keys to Office")
    inv = Inventory(manager.data)
    kitchen = inv.resolve("Kitchen")
    office = inv.resolve("Office")
    with pytest.raises(Problem, match="Home Assistant"):
        inv.edit("places", kitchen, "Renamed", [])
    with pytest.raises(Problem, match="Home Assistant"):
        inv.edit("places", kitchen, "Kitchen", [], office)
    with pytest.raises(Problem, match="Home Assistant"):
        inv.delete("places", kitchen)
    before = deepcopy(manager.data)
    assert "Home Assistant" in (await say("Move Kitchen to the garage")).text
    assert manager.data == before
    await manager.sync_areas({})
    inv = Inventory(manager.data)
    assert inv.resolve("Kitchen") == kitchen and inv.resolve("Office") == office
    assert all("area_id" not in p for p in inv.places.values())
    assert "Office, usually in Kitchen" in (await say("Find keys")).text
    assert "no recent" in (await say("Undo that")).text
    await say("Put keys back")
    assert "Kitchen" in (await say("Find keys")).text


async def test_kallax_inside_home_assistant_room(manager, say):
    await manager.sync_areas({"o": ("Office", ["Study"]), "g": ("Garage", [])})
    result = await say("Create a four by four Kallax unit in the office")
    assert "16 compartments" in result.text
    await say("Store 6 resistors in compartment D one in the Kallax unit in the study")
    await say("Store hard drives in Kallax cupboard A1 in Office")
    assert "Office, IKEA Kallax unit, D1" in (await say("Find resistors")).text
    assert "Office, IKEA Kallax unit, A1" in (await say("Find hard drives")).text
    assert "resistors" in (await say("What's in Kallax compartment D1 in Office")).text
    assert "hard drives" in (await say("What's in the office")).text
    assert len(manager.data["places"]) == 19
    before = deepcopy(manager.data)
    assert "already" in (await say("Create a 4x4 Kallax in Office")).text
    assert manager.data == before
    assert "1 to 26" in (await say("Create a 27 by 1 Kallax in Garage")).text
    assert manager.data == before
    await say("Create a 2 by 2 Kallax unit in the garage")
    await say("Store spanners in Kallax compartment A1 in Garage")
    assert "include the room" in (await say("What's in compartment A1")).text
    assert "spanners" in (await say("What's in A1 in Kallax in the Garage")).text
    assert "spanners" not in (await say("What's in the office")).text


async def test_add_grid_to_existing_cabinet(manager, say):
    await manager.sync_areas({"o": ("Office", [])})
    await say("Store keys in Kallax drawer A1 in Office")
    inv = Inventory(manager.data)
    office = inv.resolve("Office")
    cabinet = inv.resolve("Kallax")
    drawer = inv.resolve("drawer A1")
    fields = dict(
        kind="places",
        name="Kallax",
        identifier=cabinet,
        parent=office,
        rows=2,
        columns=3,
    )
    await manager.edit("save", fields, "panel", manager.data["revision"])
    inv = Inventory(manager.data)
    assert len(inv.descendants(cabinet)) == 7
    assert inv.resolve("A1", parent=cabinet) == drawer
    assert inv.item("keys")["spots"][0]["at"] == drawer
    assert (
        "keys" in (await say("What's in compartment A1 of the Kallax in Office")).text
    )
    assert inv.resolve("B3 in Kallax in the office")
    assert "Office, IKEA Kallax, drawer A1" in (await say("Find keys")).text
    assert "Undone" in (await say("Undo that", "panel")).text
    assert len(manager.data["places"]) == 3
    assert "Office, IKEA Kallax, drawer A1" in (await say("Find keys")).text
    await say("Store batteries in compartment A1 of the Kallax unit in Office")
    assert Inventory(manager.data).item("batteries")["spots"][0]["at"] == drawer
    assert len(manager.data["places"]) == 3
