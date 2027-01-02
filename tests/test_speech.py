"""Exercise the English conversation across several calls, including failures."""

import asyncio
from copy import deepcopy
from unittest.mock import Mock

import pytest

from custom_components.storage_assistant.inventory import Inventory, Problem
from custom_components.storage_assistant.manager import Manager, track_stock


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
    assert "Ikea Kallax, drawer D1" in (await say("Find resistors")).text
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
    assert "office, Kallax, drawer D1" in (await say("Find red LEDs")).text
    assert "office, Kallax, drawer D2" in (await say("Find Arduino boards")).text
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


async def delete_location(manager, pid, revision=None):
    return await manager.edit(
        "delete",
        {"kind": "places", "identifier": pid, "confirm_contents": True},
        "panel",
        manager.data["revision"] if revision is None else revision,
    )


async def test_remove_unit_recovers_nested_batches_and_undo(manager, say):
    await manager.sync_areas({"office": ("Office", [])})
    inv = Inventory(manager.data)
    room = inv.resolve("Office")
    rack = inv.add_place("Parts rack", room)
    inv.add_grid(rack, 7, 5, letters_across=True)
    drawer = inv.resolve("D1")
    inv.places[drawer]["compartment_label"] = "Drawer"
    box = inv.add_place("Tin", drawer)
    elsewhere = inv.add_place("Toolbox", room)
    inv.items["parts"] = {
        "name": "Resistors",
        "aliases": ["Components"],
        "photo": "data:image/jpeg;base64,YQ==",
        "spots": [
            {"at": box, "home": drawer, "qty": 25},
            {"at": rack, "home": rack, "qty": None},
            {"at": elsewhere, "home": elsewhere, "qty": 7},
        ],
    }
    before = deepcopy(manager.data)
    label = inv.label_contents(drawer)
    message = await delete_location(manager, rack)
    assert "1 item in Catch-all" in message
    assert manager.store.data == manager.data
    inv = Inventory(manager.store.data, "office")
    holding = inv.resolve("catch all")
    batch = inv.resolve("Catch-all Batch 2")
    assert set(inv.places) == {holding, batch, room, elsewhere}
    expected = deepcopy(before["items"])
    expected["parts"]["spots"][0].update(at=holding, home=holding)
    expected["parts"]["spots"][1].update(at=batch, home=batch)
    assert inv.items == expected
    assert "Resistors" in inv.contents("Catch-all")
    assert "25 in Catch-all" in (await say("Find components")).text
    assert "Undone" in (await say("Undo last storage change", "panel")).text
    assert manager.data["places"] == before["places"]
    assert manager.data["items"] == before["items"]
    assert Inventory(manager.data).label_contents(drawer) == label


async def test_lost_home_or_current_location_only(manager, say):
    await say("Store keys in Desk")
    await say("Take keys to Hall")
    await say("Store 3 batteries in Garage")
    await say("Take batteries to Desk")
    inv = Inventory(manager.data)
    desk, hall, garage = map(inv.resolve, ("Desk", "Hall", "Garage"))
    await delete_location(manager, desk)
    inv = Inventory(manager.data)
    holding = inv.resolve("Catch-all")
    assert inv.item("keys")["spots"] == [{"at": hall, "home": holding, "qty": None}]
    assert inv.item("batteries")["spots"] == [{"at": holding, "home": garage, "qty": 3}]
    assert (
        "Choose a new home for keys in Hall"
        in (await say("What needs putting away?")).text
    )
    assert "new home" in (await say("Where do keys belong?")).text
    assert "new home" in (await say("Put keys back")).text
    assert "Hall" in (await say("Find keys")).text
    await say("Put batteries back")
    await say("Move keys to Garage")
    assert Inventory(manager.data).item("batteries")["spots"][0]["at"] == garage
    assert not Inventory(manager.data).label_contents(holding)["items"]
    assert "Everything" in (await say("What needs putting away?")).text


async def test_repeated_deletion_reuses_slots_and_keeps_batches_editable(manager, say):
    await say("Store 5 screws in Rack")
    await say("Also store screws in Cabinet")
    await say("Store pliers in Cabinet")
    inv = Inventory(manager.data)
    rack, cabinet = inv.resolve("Rack"), inv.resolve("Cabinet")
    await delete_location(manager, rack)
    holding = Inventory(manager.data).resolve("Catch-all")
    await say("Take pliers to Catch-all")
    await delete_location(manager, cabinet)
    inv = Inventory(manager.data)
    assert len(inv.places) == 2
    assert inv.item("pliers")["spots"] == [
        {"at": holding, "home": holding, "qty": None}
    ]
    iid = inv.item_id("screws")
    await manager.edit(
        "save",
        {"kind": "items", "identifier": iid, **inv.items[iid]},
        "panel",
        manager.data["revision"],
    )
    await say("Move screws from Catch all Batch 2 to Garage")
    await say("Move screws from Catch-all to Hall")
    assert "5 in Hall" in (await say("Find screws")).text
    assert "unknown quantity in Garage" in (await say("Find screws")).text


async def test_delete_confirmation_protection_and_name_collision(manager, say):
    await manager.sync_areas({"office": ("Office", [])})
    await say("Store coins in Catch-all")
    await say("Store pins in Tray")
    inv = Inventory(manager.data)
    office, original, tray = map(inv.resolve, ("Office", "Catch-all", "Tray"))
    revision = manager.data["revision"]
    await say("Store tacks in Tray")
    before = deepcopy(manager.data)
    with pytest.raises(Problem, match="Refresh"):
        await delete_location(manager, tray, revision)
    with pytest.raises(Problem, match="confirm"):
        await manager.edit(
            "delete",
            {"kind": "places", "identifier": tray},
            "panel",
            manager.data["revision"],
        )
    with pytest.raises(Problem, match="Home Assistant"):
        await delete_location(manager, office)
    assert manager.data == before
    await delete_location(manager, tray)
    inv = Inventory(manager.data)
    root = inv.resolve("Catch-all 2")
    assert inv.resolve("Catch-all") == original
    assert inv.item("coins")["spots"][0]["at"] == original
    assert inv.item("pins")["spots"][0]["at"] == root
    with pytest.raises(Problem, match="automatically"):
        await delete_location(manager, root)
    with pytest.raises(Problem, match="automatically"):
        inv.edit("places", root, "Mine", [])
    with pytest.raises(Problem, match="automatically"):
        inv.edit("places", original, "Mine", [], root)
    with pytest.raises(Problem, match="automatically"):
        inv.add_place("Bin", root)
    with pytest.raises(Problem, match="automatically"):
        inv.add_grid(root, 2, 2)
    await manager.sync_areas({"office": ("Office", []), "new": ("Catch-all 2", [])})
    inv = Inventory(manager.data)
    assert inv.places[inv.resolve("Catch-all 2")]["area_id"] == "new"
    assert inv.resolve("Catch all 3") == root
    assert "area_id" not in inv.places[root]


async def test_empty_unit_has_no_catch_all(manager):
    inv = Inventory(manager.data)
    rack = inv.add_place("Rack")
    inv.add_grid(rack, 2, 2)
    await delete_location(manager, rack)
    assert not manager.data["places"]


async def test_room_setup_and_edit_types(manager):
    await manager.sync_areas({"o": ("Office", []), "g": ("Garage", [])})
    fields = {
        "kind": "places",
        "name": "Workshop rack",
        "aliases": ["Parts shelf"],
        "rows": 7,
        "columns": 5,
        "letters_across": True,
        "compartment_labels": {"A1": "Cupboard", "D1": "Drawer", "E7": "Pull-out bin"},
    }
    for room in ("Office", "Garage"):
        parent = Inventory(manager.data).resolve(room)
        await manager.edit(
            "save", dict(fields, parent=parent), "panel", manager.data["revision"]
        )
    assert manager.data["revision"] == 3
    assert len(manager.data["places"]) == 2 + 2 * 36
    assert not manager.data["items"]
    reply = await manager.command(
        "Store resistors in Parts shelf drawer D1", "speaker", area_id="o"
    )
    assert "Office, Workshop rack, Drawer D1" in reply.text
    before = deepcopy(manager.data)
    inv = Inventory(before, "o")
    unit = inv.resolve("Workshop rack")
    assert inv.resolve("Parts shelf Pull-out bin E7") == inv.resolve("E7")
    changes = dict(
        kind="places",
        identifier=unit,
        compartment_labels={"D1": "Box", "A1": "", "E7": "  Cable   tray  "},
    )
    await manager.edit("set_types", changes, "panel", before["revision"])
    assert manager.data["items"] == before["items"]
    inv = Inventory(manager.store.data, "o")
    assert "Box D1" in inv.find("resistors")
    assert inv.resolve("Workshop rack Box D1") == inv.resolve("D1")
    assert "compartment_label" not in inv.places[inv.resolve("A1")]
    assert inv.say(inv.resolve("E7")).endswith("Cable tray E7")
    garage = Inventory(manager.store.data, "g")
    assert garage.say(garage.resolve("D1")).endswith("Drawer D1")
    assert "Undone" in (await manager.command("Undo that", "panel")).text
    assert manager.data["places"] == before["places"]
    assert manager.data["items"] == before["items"]


async def test_grid_type_validation_is_atomic(manager):
    def grid(**changes):
        return dict(
            {"kind": "places", "name": "Tray", "columns": 2, "rows": 1}, **changes
        )

    for labels in ({"A1": "Box", "B1": "Off grid"}, {"A2": "x" * 61}):
        with pytest.raises(Problem):
            await manager.edit("save", grid(compartment_labels=labels), "panel", 0)
    assert not manager.data["places"] and not manager.data["history"]
    await manager.edit("save", grid(compartment_labels={"A2": "Box"}), "panel", 0)
    before = deepcopy(manager.data)
    unit = Inventory(manager.data).resolve("Tray")
    for revision, labels in [(1, {"A2": "Drawer", "Z9": "Basket"}), (0, {"A2": ""})]:
        with pytest.raises(Problem):
            await manager.edit(
                "set_types",
                dict(kind="places", identifier=unit, compartment_labels=labels),
                "panel",
                revision,
            )
    assert manager.data == before
    assert manager.store.data == before
    assert "Undone" in (await manager.command("Undo that", "panel")).text
    assert not manager.data["places"]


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
        "Could you add apples to my shopping list?",
        "Please add an item to my shopping list",
        "Can you add two to three?",
        "Can you add 5 minutes to the timer?",
        "Can you add a meeting to the calendar tomorrow?",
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
    assert "Office, Kallax unit, D1" in (await say("Find resistors")).text
    assert "Office, Kallax unit, A1" in (await say("Find hard drives")).text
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


async def test_spoken_addresses_and_item_variants(manager, say):
    await manager.sync_areas({"office": ("Office", ["Study"])})
    await say("Create a grid called Kallax in Office five wide and seven deep")
    inv = Inventory(manager.data)
    a1 = inv.resolve("A1")
    before = deepcopy(inv.places)
    for address in (
        "Calax A1",
        "the Kallax at position A 1",
        "Kallax, position A-one",
        "Calax in position A one",
        "position A1 of Calax",
        "slot A1 in Calax",
        "Home / Office / Calax / A1",
        "Calax in Study A1",
        "Calax A1 in Office",
        "Office, Calax, cupboard A1",
        "Calax cell A1",
    ):
        assert inv.lookup_place(address) == a1, address
    result = await manager.command(
        "Store temperature probe in Calax position A1", "voice", area_id="office"
    )
    assert "Office, Kallax, A1" in result.text
    assert "temperature probe" in (await say("What's in the Calax?")).text
    assert "A1" in (await say("Find Calax A1")).text
    await say("Store 2 Dremmel in Kallax A1")
    assert "Dremmel" in (await say("Find Dremel")).text
    assert "A1" in (await say("Where is the Dremel?")).text
    assert "2 Dremmel" in (await say("How many Dremel do I have?")).text
    assert "A1" in (await say("Where does Dremel belong?")).text
    assert manager.data["places"] == before
    await say("Store Dremel in Calax B1")
    assert "B1" in (await say("Find Dremel")).text
    assert "A1" in (await say("Find Dremmel")).text


async def test_spoken_matching_never_guesses_between_grid_units(manager):
    await manager.sync_areas(
        {"a": ("Office", []), "b": ("Shed", []), "c": ("Hall", [])}
    )
    inv = Inventory(manager.data)
    for room in ("Office", "Shed"):
        unit = inv.add_place("Kallax", inv.resolve(room))
        inv.add_grid(unit, 1, 1 if room == "Office" else 2)
    office = Inventory(manager.data, "a")
    assert office.say(office.lookup_place("Calax A1")).startswith("Office")
    with pytest.raises(Problem):
        office.lookup_place("Calax A2")
    with pytest.raises(Problem, match="include the room"):
        Inventory(manager.data, "c").lookup_place("Calax A1")
    other = inv.add_place("Calax", inv.resolve("Office"))
    assert office.lookup_place("Calax") == other


async def test_similar_items_require_a_choice_and_preserve_part_numbers(manager, say):
    await say("Store spade in Shed")
    await say("Store spare in Hall")
    result = await say("Find space")
    assert (
        "Which item" in result.text
        and "spade" in result.text
        and "spare" in result.text
    )
    await say("Store AAA batteries in Shed")
    await say("Store Model X100 in Shed")
    assert "Shed" not in (await say("Find AA batteries")).text
    assert "Shed" not in (await say("Find Model X101")).text
    await say("Store rotary tool in Hall")
    await say("Also call rotary tool Dremmel")
    assert "Hall" in (await say("Find Dremel")).text


async def test_learned_aliases_survive_restart_and_apply_to_other_cells(manager, say):
    await manager.sync_areas({"office": ("Office", [])})
    await say("Create a grid called Kallax in Office five wide and seven deep")
    await say("Store Dremmel in Kallax B2")
    manager.options["allow_learn"] = True
    before = deepcopy(manager.data)
    question = await say("Store 2 temperature probes in Calax A one")
    assert question.follow_up and "Kallax" in question.text and "Calax" in question.text
    assert manager.data == before
    assert await say("yes", "other") is None
    reply = await say("Yes")
    assert (
        not reply.follow_up
        and "Stored 2 temperature probes in Office, Kallax, A1" in reply.text
    )
    inv = Inventory(manager.data)
    assert inv.places[inv.resolve("Kallax")]["aliases"] == ["Calax"]
    assert "display_alias" not in inv.places[inv.resolve("Kallax")]
    assert inv.places.keys() == before["places"].keys()
    assert (await say("Find Dremel")).follow_up
    assert "B2" in (await say("yes")).text
    restarted = Manager(manager.store, deepcopy(manager.store.data), manager.options)
    moved = await restarted.command("Move Dremel to Calax D1", "office")
    assert not moved.follow_up and "Office, Kallax, D1" in moved.text
    assert Inventory(restarted.data).item("Dremmel")["aliases"] == ["Dremel"]
    assert len(restarted.data["items"]) == 2
    assert "Undone" in (await say("Undo that")).text
    assert not Inventory(manager.data).item("Dremmel")["aliases"]


async def test_local_correction_requires_next_reply_and_unchanged_inventory(
    manager, say
):
    await say("Store Dremmel in workshop")
    manager.options["allow_learn"] = True
    before = deepcopy(manager.data)
    for answer in ("no", "no thanks", "cancel", "find workshop"):
        assert (await say("Find Dremel")).follow_up
        await say(answer)
        assert await say("yes") is None
    await say("Find Dremel")
    manager.sessions["kitchen"].expires = 0
    assert await say("yes") is None
    await manager.command("Find Dremel", "one", owner="first")
    await manager.command("yes", "one", owner="other")
    assert manager.data == before
    await say("Find Dremel")
    await say("Store keys in garage", "other")
    assert "changed" in (await say("yes")).text
    assert not Inventory(manager.data).item("Dremmel")["aliases"]


async def test_one_correction_for_close_suggestion_no_learning_from_ambiguous_names(
    manager, say
):
    await say("Create a 2 by 2 grid called Workbench")
    await say("Store spade in Workbench A1")
    await say("Store spare in Workbench A2")
    manager.options["allow_learn"] = True
    assert not (await say("Find space")).follow_up
    assert await say("yes") is None
    assert (await say("What's in Workbanch A1?")).follow_up
    assert "spade" in (await say("yes")).text
    assert not (await say("What's in Workbanch A2?")).follow_up
    assert (await say("Find Workbench")).text.startswith("Workbench is at")
    inv = Inventory(manager.data)
    assert inv.places[inv.resolve("Workbench")]["aliases"] == ["Workbanch"]
    assert all(not item["aliases"] for item in inv.items.values())


async def learn_test_aliases(manager, say):
    await manager.sync_areas({"o": ("Office", ["Study"])})
    await say("Create a 2 by 2 grid called Kallax in Office")
    await say("Store 3 Dremmel in Kallax A1")
    await say("Also call Kallax parts shelf")
    manager.options["allow_learn"] = True
    for query in ("Find Dremel", "What's in Calax A1?"):
        assert (await say(query)).follow_up
        await say("yes")
    inv = Inventory(manager.data)
    return inv.item_id("Dremmel"), inv.resolve("Kallax")


async def test_panel_adds_single_aliases_with_learning_off(manager, say):
    iid, pid = await learn_test_aliases(manager, say)
    manager.options["allow_learn"] = False
    for kind, identifier, alias in (
        ("places", pid, "Parts rack"),
        ("items", iid, "Rotary tool"),
    ):
        before = deepcopy(manager.data)
        fields = {"kind": kind, "identifier": identifier, "alias": alias}
        await manager.edit("add_alias", fields, "panel", before["revision"])
        original = before[kind][identifier]
        assert manager.data[kind][identifier] == {
            **original,
            "aliases": [*original["aliases"], alias],
        }
        assert alias in manager.data["history"][0]["text"]
        with pytest.raises(Problem, match="Refresh"):
            await manager.edit("add_alias", fields, "panel", before["revision"])
    restarted = Manager(manager.store, deepcopy(manager.store.data), manager.options)
    result = await restarted.command("Move rotary tool to parts rack B2", "speaker")
    assert not result.follow_up and "Office, Kallax, B2" in result.text
    assert "B2" in (await restarted.command("Find Dremmel", "speaker")).text
    assert "Undone" in (await say("undo", "panel")).text
    assert manager.data["items"] == before["items"]
    assert manager.data["places"] == before["places"]


@pytest.mark.parametrize(
    ("kind", "names"),
    [
        ("items", ["Rotary tool", "Mini drill", "Engraver"]),
        ("places", ["Kalax", "Hobby rack", "Tool shelves"]),
    ],
)
async def test_panel_batch_is_one_change_and_one_undo(manager, say, kind, names):
    iid, pid = await learn_test_aliases(manager, say)
    identifier = iid if kind == "items" else pid
    before = deepcopy(manager.data)
    fields = {
        "kind": kind,
        "identifier": identifier,
        "alias": " , " + " ,  , ".join(names) + " , ",
    }
    message = await manager.edit("add_alias", fields, "panel", before["revision"])
    assert "Added 3 aliases" in message
    assert manager.data["revision"] == before["revision"] + 1
    assert manager.data["history"][1:] == before["history"]
    restarted = Manager(manager.store, deepcopy(manager.store.data))
    inv = Inventory(restarted.data)
    original = before[kind][identifier]
    assert restarted.data[kind][identifier] == {
        **original,
        "aliases": [*original["aliases"], *names],
    }
    for alias in names:
        if kind == "items":
            assert inv.item_id(alias) == iid
        else:
            assert inv.resolve(alias + " B2") == inv.resolve("Kallax B2")
    assert "Undone" in (await say("undo", "panel")).text
    assert manager.data["items"] == before["items"]
    assert manager.data["places"] == before["places"]


async def test_panel_batch_rejects_all_on_conflict_or_invalid_name(manager, say):
    iid, pid = await learn_test_aliases(manager, say)
    await say("Store keys in Office")
    inv = Inventory(manager.data)
    before = deepcopy(manager.data)
    for kind, identifier, raw, reason in [
        ("items", iid, " , , ", "Enter an alias"),
        ("items", iid, "Drill, DRILLS", "DRILLS"),
        ("items", iid, "Drill, Dremel", "Dremel"),
        ("items", iid, "Drill, Keys, Rotary tool", "Keys"),
        ("items", iid, "Drill," + "x" * 121, "Alias 2"),
        ("places", pid, "Shelf, the shelf", "shelf"),
        ("places", inv.resolve("Kallax A1"), "Box, A two", "A2"),
        ("places", inv.resolve("Office"), "Den, Study", "Study"),
    ]:
        fields = {"kind": kind, "identifier": identifier, "alias": raw}
        with pytest.raises(Problem, match=reason):
            await manager.edit("add_alias", fields, "panel", before["revision"])
        assert manager.data == manager.store.data == before


async def test_batch_limit_counts_learned_and_manual_aliases(manager, say):
    _, pid = await learn_test_aliases(manager, say)
    before = deepcopy(manager.data)
    names = [f"Alternative {i}" for i in range(14)]
    fields = {"kind": "places", "identifier": pid, "alias": ", ".join(names)}
    with pytest.raises(Problem, match="16 aliases"):
        await manager.edit(
            "add_alias",
            {**fields, "alias": fields["alias"] + ", Too many"},
            "panel",
            before["revision"],
        )
    assert manager.data == before
    await manager.edit("add_alias", fields, "panel", before["revision"])
    assert manager.data["places"][pid]["aliases"] == ["parts shelf", "Calax", *names]


async def test_panel_checks_manual_aliases_and_managed_locations(manager, say):
    iid, pid = await learn_test_aliases(manager, say)
    await say("Store keys in Office")
    inv = Inventory(manager.data)
    office = inv.resolve("Office")
    before = deepcopy(manager.data)
    for kind, identifier, names in (
        ("items", iid, ["  ", " , ", "Dremmel", "DREMEL", "key", "x" * 121]),
        ("places", pid, ["the Kallax", "  Parts  SHELF ", "calax"]),
        ("places", office, ["Study"]),
        ("places", inv.resolve("Kallax A1"), ["A two"]),
        ("items", "missing", ["spare"]),
    ):
        for alias in names:
            fields = {"kind": kind, "identifier": identifier, "alias": alias}
            with pytest.raises(Problem):
                await manager.edit("add_alias", fields, "panel", before["revision"])
    assert manager.data == before
    fields = {"kind": "places", "identifier": office, "alias": "Den"}
    await manager.edit("add_alias", fields, "panel", before["revision"])
    await manager.sync_areas({"o": ("Office", ["Study"])})
    inv = Inventory(manager.data)
    assert inv.resolve("Den") == inv.resolve("Study") == office
    assert inv.places[office]["area_aliases"] == ["Study"]
    await delete_location(manager, pid)
    fields["identifier"] = Inventory(manager.data).resolve("Catch-all")
    with pytest.raises(Problem, match="automatically"):
        await manager.edit("add_alias", fields, "panel", manager.data["revision"])


async def test_display_alias_keeps_cell_address_voice_and_inventory(manager, say):
    await manager.sync_areas({"o": ("Office", [])})
    inv = Inventory(manager.data)
    unit = inv.add_place("Kallax", inv.resolve("Office"))
    inv.add_grid(unit, 7, 5, letters_across=True)
    cell = inv.resolve("Kallax C6")
    inv.places[cell]["compartment_label"] = "Drawer"
    target = {"kind": "places", "identifier": cell}

    async def edit(action, **fields):
        return await manager.edit(
            action, {**target, **fields}, "panel", manager.data["revision"]
        )

    await edit(
        "add_alias",
        alias="Battery Drawer, Power supplies",
        display_alias="battery drawer",
    )
    assert "C6" in (await say("Store AA cells in the battery drawer")).text
    where = (await say("Where are my AA cells?")).text
    assert "the Battery Drawer (Office, Kallax, C6)" in where
    assert "Power supplies" not in where
    assert "AA cells" in (await say("What's in Power supplies?")).text
    restarted = Manager(manager.store, deepcopy(manager.store.data))
    inv = Inventory(restarted.data)
    assert inv.resolve("Kallax C6") == inv.resolve("Battery Drawer") == cell
    assert inv.places[cell]["display_alias"] == "Battery Drawer"
    assert inv.path(cell) == "Office / Kallax / C6"
    assert len(inv.places) == 37
    contents = inv.label_contents(cell)
    assert contents["display_alias"] == "Battery Drawer"
    await edit("edit_alias", alias="Battery Drawer", name="Spare batteries")
    assert manager.data["places"][cell]["display_alias"] == "Spare batteries"
    assert (
        Inventory(manager.data).label_contents(cell)["display_alias"]
        == "Spare batteries"
    )
    assert (
        "Spare batteries (Office, Kallax, Drawer C6)"
        in (await say("Find AA cells")).text
    )
    await edit(
        "edit_alias",
        alias="Power supplies",
        name="Power supplies",
        display_alias="Power supplies",
    )
    await edit("remove_alias", alias="Power supplies")
    assert "display_alias" not in manager.data["places"][cell]
    assert Inventory(manager.data).label_contents(cell)["display_alias"] is None
    assert Inventory(manager.data).say(cell) == "Office, Kallax, Drawer C6"
    assert "Undone" in (await say("undo", "panel")).text
    assert manager.data["places"][cell]["display_alias"] == "Power supplies"
    assert Inventory(manager.data).label_contents(cell) == {
        **contents,
        "display_alias": "Power supplies",
    }
    assert manager.data["items"] == restarted.data["items"]


async def test_display_alias_is_optional_local_and_atomic(manager, say):
    iid, pid = await learn_test_aliases(manager, say)
    before = deepcopy(manager.data)
    target = {"kind": "places", "identifier": pid}
    for fields in (
        {**target, "alias": "Tools", "display_alias": "Missing"},
        {
            "kind": "items",
            "identifier": iid,
            "alias": "Tools",
            "display_alias": "Tools",
        },
    ):
        with pytest.raises(Problem, match="[Dd]isplay alias"):
            await manager.edit("add_alias", fields, "panel", before["revision"])
        assert manager.data == before
    record = before["places"][pid]
    fields = {
        **target,
        "name": record["name"],
        "parent": record["parent"],
        "aliases": [*record["aliases"], "Supplies"],
        "display_alias": "Supplies",
    }
    await manager.edit("save", fields, "panel", before["revision"])
    saved = manager.data["places"][pid]
    assert saved["display_alias"] == "Supplies"
    assert saved["learned_aliases"] == record["learned_aliases"]
    with pytest.raises(Problem, match="Refresh"):
        await manager.edit(
            "save", {**fields, "display_alias": ""}, "panel", before["revision"]
        )
    await manager.edit(
        "save", {**fields, "display_alias": ""}, "panel", manager.data["revision"]
    )
    assert "display_alias" not in manager.data["places"][pid]
    assert manager.data["places"][pid]["aliases"] == fields["aliases"]
    await manager.edit("save", fields, "panel", manager.data["revision"])
    fields.pop("display_alias")
    await manager.edit(
        "save",
        {**fields, "aliases": record["aliases"]},
        "panel",
        manager.data["revision"],
    )
    assert "display_alias" not in manager.data["places"][pid]


async def test_alias_editor_preserves_learning_and_undo(manager, say):
    iid, pid = await learn_test_aliases(manager, say)
    saved = deepcopy(manager.data)
    assert set(saved["items"][iid]["learned_aliases"]) == {"Dremel"}
    fields = {"kind": "places", "identifier": pid, "alias": "Calax", "name": "Kallacks"}
    await manager.edit("edit_alias", fields, "panel", manager.data["revision"])
    inv = Inventory(manager.data)
    place = inv.places[pid]
    assert place["aliases"] == ["parts shelf", "Kallacks"]
    assert place["learned_aliases"] == {
        "Kallacks": saved["places"][pid]["learned_aliases"]["Calax"]
    }
    assert inv.resolve("Kallacks A1") == inv.resolve("Kallax A1")
    assert inv.items == saved["items"]
    before = deepcopy(manager.data)
    remove = {"kind": "items", "identifier": iid, "alias": "Dremel"}
    with pytest.raises(Problem, match="Refresh"):
        await manager.edit("remove_alias", remove, "panel", saved["revision"])
    await manager.edit("remove_alias", remove, "panel", before["revision"])
    restarted = Manager(manager.store, deepcopy(manager.store.data), manager.options)
    assert restarted.data["items"][iid] == {
        **saved["items"][iid],
        "aliases": [],
        "learned_aliases": {},
    }
    assert restarted.data["places"] == before["places"]
    assert "Undone" in (await say("undo", "panel")).text
    assert manager.data["items"] == saved["items"]
    assert manager.data["places"] == before["places"]


async def test_alias_editor_validates_names_and_protects_managed_aliases(manager, say):
    iid, pid = await learn_test_aliases(manager, say)
    await say("Store keys in Office")
    await say("Also call keys spares")
    await delete_location(manager, pid)
    inv = Inventory(manager.data)
    before = deepcopy(manager.data)
    item = {"kind": "items", "identifier": iid, "alias": "Dremel"}
    for new in ("", "   ", "Keys", "SPARES", "Dremmel", "new, name", "Dremel"):
        with pytest.raises(Problem):
            await manager.edit(
                "edit_alias", {**item, "name": new}, "panel", before["revision"]
            )
    for location, alias in (("Office", "Study"), ("Catch-all", "Catch all")):
        fields = {"kind": "places", "identifier": inv.resolve(location), "alias": alias}
        with pytest.raises(Problem):
            await manager.edit("remove_alias", fields, "panel", before["revision"])
    assert manager.data == before


async def test_legacy_aliases_from_history_require_surviving_names(manager, say):
    iid, pid = await learn_test_aliases(manager, say)
    old = deepcopy(manager.data)
    for record in [*old["items"].values(), *old["places"].values()]:
        record.pop("learned_aliases", None)
    old["history"].insert(
        0,
        {
            "text": 'I saved "deleted" as another name for Dremmel.',
            "at": "2026-01-01T00:00:00Z",
        },
    )
    restored = Manager(manager.store, old)
    inv = Inventory(restored.data)
    assert inv.places[pid]["learned_aliases"]["Calax"]["from_history"]
    assert "parts shelf" not in inv.places[pid]["learned_aliases"]
    assert list(inv.items[iid]["learned_aliases"]) == ["Dremel"]
    # Removing and re-adding a spelling manually must not restore an old date.
    inv.edit("items", iid, "Dremmel", [])
    inv.edit("items", iid, "Dremmel", ["Dremel"])
    assert not Manager(manager.store, deepcopy(restored.data)).data["items"][iid][
        "learned_aliases"
    ]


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
    assert "Office, Kallax, drawer A1" in (await say("Find keys")).text
    assert "Undone" in (await say("Undo that", "panel")).text
    assert len(manager.data["places"]) == 3
    assert "Office, Kallax, drawer A1" in (await say("Find keys")).text
    await say("Store batteries in compartment A1 of the Kallax unit in Office")
    assert Inventory(manager.data).item("batteries")["spots"][0]["at"] == drawer
    assert len(manager.data["places"]) == 3


async def test_speaker_scope_reused_names_and_explicit_override(manager):
    await manager.sync_areas({"o": ("Office", ["Study"]), "g": ("Garage", [])})

    async def speak(command, area_id="o"):
        return await manager.command(command, ("voice", area_id), area_id=area_id)

    for room in ("g", "o"):
        reply = await speak(
            "Create a grid called Parts Rack five wide and seven deep", room
        )
        assert "35 compartments" in reply.text
    inv = Inventory(manager.data)
    office = inv.resolve("Office")
    rack = inv.resolve("Parts Rack", parent=office)
    assert inv.places[rack]["letters_across"]
    assert {inv.places[i]["name"] for i in inv.descendants(rack) - {rack}} == {
        f"{letter}{n}" for letter in "ABCDE" for n in range(1, 8)
    }
    assert (
        "Office, Parts Rack, D1"
        in (await speak("Store resistors in Parts Rack D1")).text
    )
    assert (
        "Garage, Parts Rack, E7"
        in (await speak("Store hammer in Parts Rack E7 in Garage")).text
    )
    assert (
        "Office, Parts Rack, A1"
        in (await speak("Store coins in Parts Rack A1 in the study", "g")).text
    )
    assert "Garage" in (await speak("Find hammer")).text
    assert "resistors" in (await speak("What's in Parts Rack D1")).text
    assert "resistors" not in (await speak("What's in Parts Rack D1", "g")).text
    assert (await speak("Store resistors in Parts Rack D1", "g")).follow_up
    assert "Garage" in (await speak("add", "g")).text
    where = (await speak("Find resistors")).text
    assert "Garage" in where and "Office" in where
    assert len(manager.data["places"]) == 74
    before = deepcopy(manager.data)
    assert (await speak("Store wire in Parts Rack D1", None)).follow_up
    assert manager.data == before
    assert "Office, Craft box" in (await speak("Store pins in Craft box")).text
    assert (await speak("Start tidying in Parts Rack E7")).follow_up
    await speak("screws and nails")
    await speak("finished")
    assert "Office, Parts Rack, E7" in (await speak("Find nails", "g")).text


async def test_configurable_grid_label_and_orientation(manager):
    await manager.sync_areas({"l": ("Loft", [])})
    room = Inventory(manager.data).resolve("Loft")

    async def save(**kwargs):
        await manager.edit(
            "save", {"kind": "places", **kwargs}, "panel", manager.data["revision"]
        )

    await save(name="Seed trays", parent=room, columns=3, rows=6, letters_across=True)
    inv = Inventory(manager.data)
    unit = inv.resolve("Seed trays")
    cell = inv.resolve("C6", parent=unit)
    await save(
        identifier=cell, name="C6", parent=unit, compartment_label="Slide-out bin"
    )
    result = await manager.command("Store beans in Seed trays C6", "seed", area_id="l")
    assert "Loft, Seed trays, Slide-out bin C6" in result.text
    await save(identifier=unit, name="Seed trays", parent=room, letters_across=False)
    inv = Inventory(manager.data)
    assert not inv.places[unit]["letters_across"]
    assert inv.resolve("Slide-out bin C6", parent=unit) == cell
    assert inv.item("beans")["spots"][0]["at"] == cell
    assert len(inv.descendants(unit)) == 19


async def test_previous_unit_names_and_speaker_room(manager):
    await manager.sync_areas({"o": ("Office", []), "s": ("Shed", [])})
    for area in ("o", "s"):
        await manager.command(
            "Create a 4 by 4 grid called IKEA Kallax unit", area, area_id=area
        )
    assert (
        "Office, IKEA Kallax unit, D1"
        in (
            await manager.command("Store resistors in Kallax D1", "o", area_id="o")
        ).text
    )
    assert (
        "Shed, IKEA Kallax unit, D1"
        in (await manager.command("Store drill in Kallax D1", "s", area_id="s")).text
    )
    assert len(manager.data["places"]) == 36


async def test_new_grid_in_another_room_and_no_speaker(manager, say):
    await manager.sync_areas({"h": ("Hall", []), "w": ("Workshop", [])})
    reply = await manager.command(
        "Create a grid called Thread organiser two wide and three deep in the Workshop",
        "voice",
        area_id="h",
    )
    assert "6 compartments in Workshop, Thread organiser" in reply.text
    assert (
        "Workshop, Thread organiser, B3"
        in (await say("Store cotton in Thread organiser B3")).text
    )
    assert (
        "Hall, Thread organiser, B3"
        in (
            await manager.command(
                "Store silk in Thread organiser B3", "voice", area_id="h"
            )
        ).text
    )
    assert (
        "Workshop" in (await manager.command("Find cotton", "voice", area_id="h")).text
    )
    assert "Hall" in (await manager.command("Find silk", "voice", area_id="w")).text


@pytest.mark.parametrize(
    "text",
    [
        "Can you store resistors in Parts Rack D1?",
        "Hey Nabu, please store resistors in Parts Rack D1.",
        "Could you please add resistors to Parts Rack D1?",
        "Add an item called resistors in Parts Rack D1",
        "Please add a new item named resistors to my inventory in Parts Rack D1",
        "Ask Storage Assistant to store resistors in Parts Rack D1",
        "Storage Assistant, please store resistors in Parts Rack D1",
        "I want to record an item called resistors in Parts Rack D1",
    ],
)
async def test_natural_storage_requests(text, manager):
    await manager.sync_areas({"o": ("Office", [])})
    result = await manager.command(text, "speaker", area="Office", area_id="o")
    assert result.text == "Stored resistors in Office, Parts Rack, D1."
    assert len(manager.data["items"]) == 1


async def test_add_item_prompts(manager, say):
    assert (await say("I'd like to add an item to my inventory")).follow_up
    assert (await say("It's called a tape measure")).follow_up
    assert not manager.data["items"]
    assert "drawer D1" in (await say("In drawer D1")).text
    assert "drawer D1" in (await say("Find tape measure")).text
    assert (await say("Add an item to the garage")).follow_up
    assert "garage" in (await say("spare fuses")).text
    assert (await say("Store an item")).follow_up
    assert "spanners" in (await say("3 spanners in the workshop")).text
    assert "3 spanners" in (await say("find spanners")).text
    assert (await say("Add an item")).follow_up
    assert (await say("cancel")).text == "Cancelled. Nothing changed."
    assert len(manager.data["items"]) == 3


async def test_routing_diagnostic_and_here(manager):
    await manager.sync_areas({"o": ("Office", [])})

    async def speak(text):
        return await manager.command(text, "speaker", area="Office", area_id="o")

    before = deepcopy(manager.data)
    assert "Office" in (await speak("Storage Assistant status")).text
    assert manager.data == before
    assert (await speak("Add an item")).follow_up
    assert (await speak("spare badges")).follow_up
    assert "Office" in (await speak("here")).text
    assert "Office" in (await speak("Find spare badges")).text


async def test_consumable_editor_and_voice_cycle(manager, say):
    await say("Store 5 AA batteries in Office drawer")
    inv = Inventory(manager.data)
    iid = inv.item_id("AA batteries")
    spot = inv.items[iid]["spots"][0]
    fields = dict(
        kind="items",
        identifier=iid,
        name="AA batteries",
        aliases=["penlights"],
        consumable=True,
        minimum=2,
        spots=[spot],
    )
    await manager.edit("save", fields, "admin", manager.data["revision"])
    original = deepcopy(manager.data["items"])
    assert not original[iid]["shopping"] and not original[iid]["notify"]
    assert "Stock is low" in (await say("I've used three penlights")).text
    assert "2 AA batteries" in (await say("What am I running low on?")).text
    assert "Out of stock" in (await say("I used another two")).text
    empty = deepcopy(manager.data)
    assert "Only 0" in (await say("I used one AA battery")).text
    assert manager.data == empty
    assert empty["items"][iid]["spots"][0]["qty"] == 0
    assert not Inventory(empty).label_contents(spot["at"])["items"]
    assert "AA batteries" not in (await say("What's in Office drawer?")).text
    assert "out of AA batteries" in (await say("Find penlights")).text
    assert "12 left" in (await say("I bought another twelve")).text
    assert (
        "12 AA batteries" in (await say("How many AA batteries do I have left?")).text
    )
    assert "No tracked items" in (await say("What's running low?")).text
    assert (await say("Undo that")).text == "Undone."
    assert manager.data["items"] == empty["items"]
    assert (await say("I've bought more AA batteries")).follow_up
    assert (await say("five")).text.startswith("Added 5")
    assert manager.data["items"] == original
    assert manager.store.data == manager.data
    await say("I used a penlight")
    assert "4 AA batteries" in (await say("Find penlights")).text


async def test_consumable_multiple_sources_totals_and_units(manager, say):
    await say("Store 2 coffee pods in Kitchen as a consumable")
    await say("Also store 5 coffee pods in Office")
    iid = Inventory(manager.data).item_id("coffee pods")
    item = manager.data["items"][iid]
    await manager.edit(
        "save",
        dict(
            kind="items",
            identifier=iid,
            name="coffee pods",
            minimum=3,
            unit="packs",
            spots=item["spots"],
        ),
        "admin",
        manager.data["revision"],
    )
    assert (await say("I used 2 packs of coffee pods")).follow_up
    assert "5 in total" in (await say("From Kitchen")).text
    assert "No tracked items" in (await say("What's low?")).text
    assert "3 in total" in (await say("I used 2 coffee pods from Office")).text
    assert "3 packs of coffee pods" in (await say("What are we low on?")).text
    before = deepcopy(manager.data)
    assert (await say("I bought 12 more coffee pods")).follow_up
    assert (await say("Loft")).follow_up
    assert manager.data == before
    assert "15 in total" in (await say("In Kitchen")).text
    assert (
        "16 in total" in (await say("I bought a pack of coffee pods for Kitchen")).text
    )
    assert "No tracked items" in (await say("List low stock")).text
    assert "16 packs of coffee pods" in (await say("Find coffee pods")).text
    assert "item name" in (await say("I bought another 2", "other")).text


async def test_consumable_validation_and_save_boundaries(manager, say):
    await say("Store glue in Garage")
    pid = next(iter(manager.data["places"]))
    before = deepcopy(manager.data)
    fields = dict(
        kind="items",
        name="Paint",
        consumable=True,
        minimum=0,
        spots=[{"at": pid, "home": pid, "qty": 0}],
    )
    for extra in (
        {"minimum": -1},
        {"minimum": True},
        {"minimum": 1000000000},
        {"unit": "x" * 31},
        {"consumable": False},
        *(
            {"spots": [{"at": pid, "home": pid, "qty": q}]}
            for q in (-1, None, False, 1.5, 1000000000)
        ),
    ):
        with pytest.raises(Problem):
            await manager.edit("save", {**fields, **extra}, "admin", before["revision"])
        assert manager.data == before
    await manager.edit("save", fields, "admin", before["revision"])
    assert "0 Paint" in (await say("List low stock")).text
    assert "Consumable" in (await say("I bought 2 glue")).text
    published = []
    manager.listeners.add(lambda *args: published.append(args))

    async def fail_save(data):
        raise OSError("disk full")

    manager.store.async_save = fail_save
    with pytest.raises(OSError):
        await say("I bought two Paint")
    assert (
        not published and Inventory(manager.data).item("Paint")["spots"][0]["qty"] == 0
    )


async def test_checkout_means_consume_only_for_supplies(manager, say):
    await say("Store 2 drills in Garage")
    before = deepcopy(manager.data)
    assert "Only consumables" in (await say("Check out a drill")).text
    assert await say("Check out a movie") is None
    assert manager.data == before
    await say("Store 3 AA batteries in Garage as a consumable")
    assert "2 left" in (await say("Check out an AA battery")).text
    assert (await say("I checked out AA batteries")).follow_up
    assert "Out of stock" in (await say("two")).text
    assert "Only 0" in (await say("Check out 1 AA battery")).text
    assert "3 left" in (await say("I bought three AA batteries")).text
    await say("Also store 4 AA batteries in Hall")
    assert (await say("I've checked out 2 AA batteries")).follow_up
    assert "2 left in Hall" in (await say("from Hall")).text
    assert "5 AA batteries" in (await say("How many AA batteries do I have?")).text


@pytest.mark.parametrize("consumable", [False, True])
async def test_item_description_lifecycle(manager, say, consumable):
    await manager.sync_areas({"office": ("Office", []), "hall": ("Hall", [])})
    room = Inventory(manager.data).resolve("Office")
    fields = {
        "kind": "items",
        "name": "Batteries",
        "consumable": consumable,
        "spots": [{"at": room, "home": room, "qty": 4}],
    }

    async def save(**changes):
        await manager.edit(
            "save", {**fields, **changes}, "panel", manager.data["revision"]
        )

    note = "For the kitchen scales\nModel AB-123 & spares"
    await save(description="  " + note.replace("\n", "\r\n") + "  ")
    iid = Inventory(manager.data).item_id("Batteries")
    fields["identifier"] = iid
    stored = Manager(manager.store, deepcopy(manager.store.data))
    assert stored.data["items"][iid]["description"] == note
    assert "AB-123" not in str(manager.data["history"])
    assert "AB-123" not in (await say("Find batteries")).text
    await save(tags=["Household"])
    assert manager.data["items"][iid]["description"] == note
    history = deepcopy(manager.data.get("stock_history"))
    await save(description="a" * 1000)
    assert manager.data["items"][iid]["description"] == "a" * 1000
    before = deepcopy(manager.data)
    with pytest.raises(Problem, match="1,000"):
        await save(description="b" * 1001)
    with pytest.raises(Problem, match="only be saved on items"):
        await save(kind="places", description="Office")
    assert manager.data == before
    await manager.command("undo", "panel")
    assert manager.data["items"][iid]["description"] == note
    assert manager.data.get("stock_history") == history
    await say("Move batteries to Hall")
    assert manager.data["items"][iid]["spots"][0]["at"] == Inventory(
        manager.data
    ).resolve("Hall")
    assert manager.data["items"][iid]["description"] == note
    fields["spots"] = manager.data["items"][iid]["spots"]
    await save(description=" \n ")
    assert "description" not in manager.data["items"][iid]
    assert manager.data.get("stock_history") == history


async def test_tag_edit_lookup_and_undo(manager, say):
    await say("Store Torch in Toolbox")
    await say("Also store Torch in Hall")
    await say("Store First aid kit in Garage")
    await say("Store Camping chair in Shed")
    await say("Store Spare items in Loft")
    assert "Loft" in (await say("Find spare items")).text
    inv = Inventory(manager.data)

    async def save(title, **fields):
        item = Inventory(manager.data).item(title)
        await manager.edit(
            "save",
            {
                "kind": "items",
                "identifier": inv.item_id(title),
                "name": title,
                "spots": item["spots"],
                **fields,
            },
            "kitchen",
            manager.data["revision"],
        )

    await save("Torch", tags=[" Camping ", "camping", "", "First  Aid", "Prepping"])
    await save("First aid kit", tags=["CAMPING"])
    await save("Camping chair", tags=["Camping extras"])
    await save("Torch", aliases=["Flashlight"])
    saved = deepcopy(manager.store.data)
    assert Inventory(saved).item("Torch")["tags"] == [
        "Camping",
        "First Aid",
        "Prepping",
    ]
    for text in (
        "List items tagged camping",
        "Find all my camping items",
        "Can you list all the items tagged camping?",
        "Where are my camping items?",
        "Show me items tagged with CAMPING",
    ):
        reply = (await say(text)).text
        assert reply.count("Torch") == 1
        assert all(
            word in reply for word in ("Hall", "Toolbox", "First aid kit", "Garage")
        )
        assert "chair" not in reply and "Shed" not in reply
    assert "Torch" in (await say("List items tagged first aid")).text
    assert "No items" in (await say("Find items tagged camp")).text
    assert manager.data == saved
    assert (
        "Prepping"
        in Inventory(Manager(manager.store, saved).data).item("Torch")["tags"]
    )
    for tags in (["x" * 61], ["a,b"], [str(i) for i in range(33)]):
        with pytest.raises(Problem, match="tag"):
            await save("Torch", tags=tags)
    assert manager.data == saved
    await save("Torch", tags=[])
    assert "No items" in (await say("List items tagged Prepping")).text
    await say("Undo that")
    await say("Take Torch from Hall to Office")
    assert "Office" in (await say("List items tagged Prepping")).text


async def test_stock_history_upgrade_edits_undo_and_removal(manager, say):
    await say("Store 6 batteries in Office as a consumable")
    await say("Also store 2 batteries in Shed")
    await say("Store torch in Shed")
    iid = Inventory(manager.data).item_id("batteries")
    assert [p[1:] for p in manager.data["stock_history"][iid]] == [
        [6, "start"],
        [8, "adjust"],
    ]
    # Upgrade an old inventory, including a text log but no numeric samples.
    del manager.data["stock_history"]
    assert track_stock(manager.data)
    assert not track_stock(manager.data)
    baseline = deepcopy(manager.data["stock_history"])
    assert list(baseline) == [iid]
    assert baseline[iid][0][1:] == [8, "start"]
    assert (await say("I used 2 batteries")).follow_up
    assert manager.data["stock_history"] == baseline
    await say("From Shed")
    await say("I bought 3 batteries for Office")
    points = manager.data["stock_history"][iid]
    assert [p[1:] for p in points] == [[8, "start"], [6, "use"], [9, "restock"]]
    assert [p[0] for p in points] == sorted(p[0] for p in points)
    await say("I used 99 batteries from Office")
    assert manager.data["stock_history"][iid] == points
    await say("Undo that")
    assert manager.data["stock_history"][iid] == points[:-1]
    fields = dict(
        kind="items",
        identifier=iid,
        name="AA cells",
        spots=deepcopy(manager.data["items"][iid]["spots"]),
        minimum=4,
    )
    await manager.edit("save", fields, "panel", manager.data["revision"])
    assert manager.data["stock_history"][iid] == points[:-1]
    spots = deepcopy(fields["spots"])
    spots[0]["qty"] = 3
    await manager.edit(
        "save", dict(fields, spots=spots), "panel", manager.data["revision"]
    )
    assert manager.data["stock_history"][iid][-1][1:] == [3, "adjust"]
    assert manager.store.data == manager.data
    saved = deepcopy(manager.data["stock_history"])
    await manager.edit("delete", fields, "panel", manager.data["revision"])
    assert iid not in manager.data["stock_history"]
    await manager.command("undo", "panel")
    assert manager.data["stock_history"] == saved
    await manager.edit(
        "save",
        dict(fields, consumable=False, spots=spots[:1]),
        "panel",
        manager.data["revision"],
    )
    assert iid not in manager.data["stock_history"]


async def test_stock_history_limit_and_atomic_save(manager, say, monkeypatch):
    monkeypatch.setattr(
        "custom_components.storage_assistant.manager.MAX_STOCK_POINTS", 3
    )
    await say("Store 4 batteries in Office as a consumable")
    iid = Inventory(manager.data).item_id("batteries")
    for _ in range(3):
        await say("I used one battery")
    assert [p[1:] for p in manager.data["stock_history"][iid]] == [
        [3, "start"],
        [2, "use"],
        [1, "use"],
    ]
    before = deepcopy(manager.data)
    monkeypatch.setattr(
        manager.store, "async_save", Mock(side_effect=OSError("disk full"))
    )
    with pytest.raises(OSError):
        await say("I used one battery")
    assert manager.data == before == manager.store.data
    assert manager.undo[1]["stock_history"][iid][0][1:] == [4, "start"]


async def test_panel_stock_steps_are_per_location_and_revision_checked(manager, say):
    await say("Store 2 batteries in Hall as a consumable")
    await say("Also store 1 batteries in Shed")
    await say("Store Hammer in Shed")
    inv = Inventory(manager.data)
    iid = inv.item_id("batteries")
    inv.items[iid]["tags"] = ["Camping"]
    fields = {
        "kind": "items",
        "identifier": iid,
        "location_id": inv.resolve("Shed"),
        "operation": "use",
    }
    revision = manager.data["revision"]

    async def step(rev=None, **updates):
        return await manager.edit(
            "adjust_stock",
            {**fields, **updates},
            "kitchen",
            manager.data["revision"] if rev is None else rev,
        )

    def counts():
        return [s["qty"] for s in manager.data["items"][iid]["spots"]]

    assert counts() == [2, 1]
    listener = Mock()
    manager.listeners.add(listener)
    assert "0 left in Shed" in await step()
    assert counts() == [2, 0]
    assert manager.data["items"][iid]["tags"] == ["Camping"]
    assert "Used" in manager.data["history"][0]["text"]
    before = deepcopy(manager.data)
    with pytest.raises(Problem, match="changed"):
        await step(revision, operation="restock")
    for updates in (
        {},
        {"kind": "places"},
        {"identifier": inv.item_id("Hammer")},
        {"identifier": "missing"},
        {"operation": "delete"},
        {"location_id": "missing"},
    ):
        with pytest.raises(Problem):
            await step(**updates)
    assert before == manager.data
    listener.assert_called_once()
    await step(operation="restock")
    assert counts() == [2, 1]
    await say("Undo that")
    assert counts() == [2, 0]


async def test_spoken_tag_commands_only_change_named_tags_with_permission(manager, say):
    await say("Store Torch in Hall")
    before = deepcopy(manager.data)
    tag = "Tag the torch as camping and prepping"
    remove = "Remove the camping tag from the torch"
    for text in (tag, remove, "Add the camping tag to the torch"):
        assert "Change item tags" in (await say(text)).text
        assert manager.data == before
    manager.options["allow_tags"] = True

    def tags():
        return Inventory(manager.data).item("Torch")["tags"]

    assert "camping and prepping" in (await say(tag)).text
    assert tags() == ["camping", "prepping"]
    saved = deepcopy(manager.data)
    assert "already" in (await say(tag)).text
    assert "Nothing changed" in (await say("Remove the camp tag from the torch")).text
    assert manager.data == saved
    assert "Hall" in (await say("List items tagged camping")).text
    await say(remove)
    assert tags() == ["prepping"]
    assert "No items" in (await say("List items tagged camping")).text
    await say("Undo that")
    assert tags() == ["camping", "prepping"]
    await say("Can you tag the torch with first aid, winter, and camping?")
    assert tags() == ["camping", "prepping", "first aid", "winter"]
    await say("Please remove the camping and winter tags from the torch")
    assert tags() == ["prepping", "first aid"]
    await say("Add the travel tag to the torch")
    assert tags() == ["prepping", "first aid", "travel"]
    saved = deepcopy(manager.data)
    assert "don't have a record" in (await say("Tag the missing torch as camping")).text
    assert manager.data == saved
    assert manager.data["places"] == before["places"]


async def test_store_with_tags_in_one_utterance_and_undo(manager, say):
    manager.options = {"allow_tags": True}
    await manager.sync_areas({"office": ("Office", [])})
    await say("Create a grid called Kallax five wide and seven deep in Office")
    before = deepcopy(manager.data)
    phrase = "Store the torch in Kallax A1 and tag it as camping and prepping"
    result = await manager.command(phrase, "kitchen", area="Office", area_id="office")
    assert not result.follow_up
    assert "Office, Kallax, A1" in result.text and "camping and prepping" in result.text
    inv = Inventory(manager.data)
    item = inv.item("torch")
    assert item["tags"] == ["camping", "prepping"]
    assert item["spots"][0]["at"] == inv.resolve("Kallax A1")
    assert manager.data["places"] == before["places"]
    assert manager.data["revision"] == before["revision"] + 1
    assert manager.data["history"][0]["text"] == result.text
    for tag in item["tags"]:
        assert "torch" in (await say("List items tagged " + tag)).text
    saved = deepcopy(manager.data)
    await say(phrase)
    assert manager.data == saved
    await say("Undo that")
    assert manager.data["items"] == before["items"]
    assert manager.data["places"] == before["places"]


async def test_tagged_placement_waits_for_followups_and_preserves_existing_tags(
    manager, say
):
    manager.options = {"allow_tags": True}
    await say("Store 3 torches in Desk and tag them with emergency")
    before = deepcopy(manager.data)
    ask = "Store the torch in Hall and tag it as camping and first aid"
    assert (await say(ask)).follow_up
    assert manager.data == before
    await say("cancel")
    assert manager.data == before
    assert (await say(ask)).follow_up
    await say("Move it")
    inv = Inventory(manager.data)
    item = inv.item("torch")
    assert item["tags"] == ["emergency", "camping", "first aid"]
    assert item["spots"] == [
        {"at": inv.resolve("Hall"), "home": inv.resolve("Hall"), "qty": 3}
    ]
    await say("Store a torch in Hall, and tag it as Camping, Hiking and emergency")
    item = Inventory(manager.data).item("torch")
    assert item["tags"] == ["emergency", "camping", "first aid", "Hiking"]
    assert len(item["spots"]) == 1 and item["spots"][0]["qty"] == 3
    assert (await say("Store torch in Desk and tag it as travel")).follow_up
    await say("keep both")
    item = Inventory(manager.data).item("torch")
    assert len(item["spots"]) == 2 and "travel" in item["tags"]


async def test_tagged_store_quantity_and_address_prompts(manager, say):
    manager.options = {"allow_tags": True}
    await manager.sync_areas({"office": ("Office", [])})
    result = await say(
        "Store batteries in Office as a consumable and tag them as spares"
    )
    assert result.follow_up and not manager.data["items"]
    await say("eight")
    supply = Inventory(manager.data).item("batteries")
    assert supply["consumable"] and supply["tags"] == ["spares"]
    assert supply["spots"][0]["qty"] == 8
    assert (await say("Store tent and tag it with camping")).follow_up
    await say("in Loft")
    assert Inventory(manager.data).item("tent")["tags"] == ["camping"]
    assert (await say("Add an item")).follow_up
    await say("compass in Loft and tag it as camping and hiking")
    assert Inventory(manager.data).item("compass")["tags"] == ["camping", "hiking"]
    await manager.command(
        "Store tools here and tag them as DIY",
        "office",
        area="Office",
        area_id="office",
    )
    inv = Inventory(manager.data)
    assert inv.item("tools")["spots"][0]["at"] == inv.resolve("Office")
    assert inv.item("tools")["tags"] == ["DIY"]


async def test_rejected_tagged_store_leaves_no_item_or_location(manager, say):
    before = deepcopy(manager.data)
    command = "Store torch in Parts rack A1 and tag it as "
    assert "Change item tags" in (await say(command + "camping")).text
    assert manager.data == before
    manager.options = {"allow_tags": True}
    for invalid in ("", "camping, " + "x" * 61, ", ".join(str(i) for i in range(33))):
        assert "tag" in (await say(command + invalid)).text
        assert manager.data == before
    assert (await say("Store torch and tag it as camping")).follow_up
    manager.options["allow_tags"] = False
    assert "Change item tags" in (await say("in Office")).text
    assert manager.data == before


async def test_store_multiple_items_in_one_command(manager, say):
    manager.options = {"allow_tags": True}
    await manager.sync_areas({"o": ("Office", [])})
    await say("Create a grid called Kallax five wide and seven deep in Office")
    previous = deepcopy(manager.data)
    text = "Store the torch, tent pegs and camping stove in Kallax A1 and tag them all as camping"
    reply = await say(text)
    assert not reply.follow_up and "Office, Kallax, A1" in reply.text
    assert manager.data["revision"] == previous["revision"] + 1
    assert manager.data["places"] == previous["places"]
    inv = Inventory(manager.data)
    assert len(inv.items) == 3
    pid = inv.lookup_place("Kallax A1")
    found = (await say("List items tagged camping")).text
    for title in ("torch", "tent pegs", "camping stove"):
        item = inv.item(title)
        assert item["name"] == title and item["tags"] == ["camping"]
        assert item["spots"] == [{"at": pid, "home": pid, "qty": None}]
        assert title in found
    assert "Nothing changed" in (await say(text)).text
    assert manager.data["revision"] == previous["revision"] + 1
    assert "Undone" in (await say("Undo that")).text
    assert manager.data["items"] == previous["items"]


async def test_group_move_add_and_cancel_keep_all_items_together(manager, say):
    manager.options = {"allow_tags": True}
    await say("Store torch in garage")
    await say("Also store torch in study")
    await say("Store hammer in shed and tag it as tools")
    original = deepcopy(manager.data)
    command = (
        "Store tent, torch, and hammer in van and tag them all as camping and first aid"
    )
    assert "torch" in (await say(command)).text
    assert (await say("move")).follow_up
    assert "hammer" in (await say("from garage")).text
    assert manager.data == original
    await say("cancel")
    assert manager.data == original
    await say(command)
    assert "hammer" in (await say("move from garage")).text
    assert not (await say("add")).follow_up
    inv = Inventory(manager.data)
    assert manager.data["revision"] == original["revision"] + 1
    for title in ("tent", "torch", "hammer"):
        assert inv.lookup_place("van") in {s["at"] for s in inv.item(title)["spots"]}
    assert [len(inv.item(t)["spots"]) for t in ("tent", "torch", "hammer")] == [1, 2, 2]
    assert inv.item("hammer")["tags"] == ["tools", "camping", "first aid"]
    assert inv.item("torch")["tags"] == ["camping", "first aid"]


async def test_group_counts_here_and_consumables(manager, say):
    await manager.sync_areas({"o": ("Office", [])})
    await manager.command(
        "Store two lights and 12 tent pegs here", "voice", area="Office", area_id="o"
    )
    inv = Inventory(manager.data)
    for title, count in (("lights", 2), ("tent pegs", 12)):
        spot = inv.item(title)["spots"][0]
        assert spot["qty"] == count and spot["at"] == inv.lookup_place("Office")
    before = deepcopy(manager.data)
    question = await say("Store 5 batteries and tea bags in cupboard as consumables")
    assert question.follow_up and "tea bags" in question.text
    assert manager.data == before
    assert not (await say("ten")).follow_up
    inv = Inventory(manager.data)
    assert inv.item("tea bags")["spots"][0]["qty"] == 10
    assert inv.item("batteries")["consumable"]


async def test_group_validation_and_existing_compound_names(manager, say):
    await say("Store torch in shed")
    inv = Inventory(manager.data)
    inv.item("torch")["aliases"] = ["flashlight", "lamp"]
    inv.item("torch")["name"] = "nuts and bolts"
    before = deepcopy(manager.data)
    assert "already" in (await say("Store nuts and bolts in shed")).text
    assert (
        "Change item tags"
        in (await say("Store hammer and pegs in garage and tag both as DIY")).text
    )
    assert "only once" in (await say("Store lamp and flashlight in shed")).text
    assert "only once" in (await say("Store hammer, axe and Hammer in garage")).text
    assert (
        "up to 20"
        in (
            await say("Store " + ", ".join(f"tool{i}" for i in range(21)) + " in shed")
        ).text
    )
    assert manager.data == before
    await say("Store keys, top drawer in Office")
    assert "top drawer" in (await say("Find keys")).text
    assert len(manager.data["items"]) == 2


async def test_group_asks_for_one_destination_and_handles_spoken_alias(manager, say):
    manager.options = {"allow_tags": True, "allow_learn": True}
    await say("Create a grid called Kallax five wide and seven deep")
    await say("Store torch in Kallax D1")
    reply = await say("Store pegs, torch and stove and tag them all as camping")
    assert reply.follow_up and "Where" in reply.text
    alias = await say("Calax A1")
    assert (
        alias.follow_up
        and "pegs, torch and stove" in alias.text
        and "Kallax" in alias.text
    )
    question = await say("yes")
    assert question.follow_up and "Move or add" in question.text
    inv = Inventory(manager.data)
    assert inv.lookup_place("Calax A1") == inv.lookup_place("Kallax A1")
    assert len(inv.items) == 1 and not inv.item("torch").get("tags")
    await say("move")
    inv = Inventory(manager.data)
    assert len(inv.items) == 3
    for title in ("pegs", "torch", "stove"):
        assert inv.item(title)["tags"] == ["camping"]
        assert inv.item(title)["spots"][0]["at"] == inv.lookup_place("Kallax A1")


async def test_store_many_late_tag_failure_discards_earlier_changes(manager, say):
    manager.options = {"allow_tags": True}
    await say("Store torch in shed")
    Inventory(manager.data).item("torch")["tags"] = [f"tag{i}" for i in range(32)]
    before = deepcopy(manager.data)
    result = await say("Store hammer and torch in shed and tag both as camping")
    assert "32" in result.text
    assert manager.data == before
