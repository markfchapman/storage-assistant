"""The label reader uses a narrow authenticated command separate from panel management."""

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import probatio as vol
import pytest
from homeassistant.auth.models import User
from homeassistant.exceptions import Unauthorized

from custom_components.storage_assistant import websocket, websocket_contents
from custom_components.storage_assistant.const import DOMAIN, HOUSEHOLD_SCANS
from custom_components.storage_assistant.inventory import Inventory
from custom_components.storage_assistant.manager import Manager


def test_reader_does_not_accept_queries_or_edits():
    request = {"id": 1, "type": DOMAIN + "/contents", "location": "b" * 32}
    for fields in (
        {"location": ""},
        {"location": "all"},
        {"location": "b" * 32 + "\n"},
        {"location": None},
        {"action": "save"},
        {"text": "Find keys"},
        {"fields": {}},
    ):
        with pytest.raises(vol.Invalid):
            websocket_contents._ws_schema({**request, **fields})


@pytest.mark.asyncio
async def test_household_read_only_labels():
    manager = Manager(AsyncMock(), None)
    hass = SimpleNamespace(data={DOMAIN: manager})
    await manager.sync_areas({"o": ("Office", ["Study"]), "h": ("Hall", [])})
    for command in (
        "Store 25 resistors in Parts Rack D2 in Office",
        "Also store 17 resistors in Parts Rack A2 in Office",
        "Store keys in Hall",
        "Take keys to Parts Rack D2 in Office",
        "Store leads in Pouch in Parts Rack D2 in Office",
        "Store notebook in Office",
    ):
        await manager.command(command, "speaker")
    inv = Inventory(manager.data)
    label = inv.resolve("Parts Rack D2")
    inv.places[label].update(
        compartment_label="Drawer",
        photo="private",
        aliases=["Battery Drawer", "Secret drawer"],
        display_alias="Battery Drawer",
    )
    inv.places[inv.resolve("Parts Rack")].update(
        aliases=["Private unit name"], display_alias="Private unit name"
    )
    inv.places[inv.resolve("Pouch")].update(
        aliases=["Private pouch name"], display_alias="Private pouch name"
    )
    inv.item("keys").update(
        aliases=["secret"],
        photo="private",
        tags=["Camping"],
        description="Private note",
    )
    before = deepcopy(manager.data)
    request = websocket_contents._ws_schema(
        {"id": 1, "type": DOMAIN + "/contents", "location": label}
    )
    member = User("Member", Mock(), is_active=True)
    connection = Mock(user=member)
    with pytest.raises(Unauthorized):
        websocket_contents(hass, connection, request)
    manager.options = {HOUSEHOLD_SCANS: True}
    for user in (None, User("Inactive", Mock())):
        with pytest.raises(Unauthorized):
            websocket_contents(hass, Mock(user=user), request)
    websocket_contents(hass, connection, request)
    connection.send_result.assert_called_once_with(
        1,
        {
            "name": "D2",
            "compartment_label": "Drawer",
            "display_alias": "Battery Drawer",
            "parent": "Office / Parts Rack",
            "items": [
                {"name": "keys", "spots": [{"location": "", "qty": None}]},
                {"name": "leads", "spots": [{"location": "Pouch", "qty": None}]},
                {"name": "resistors", "spots": [{"location": "", "qty": 25}]},
            ],
        },
    )
    for action in (
        "list",
        "stock_history",
        "export",
        "command",
        "save",
        "adjust_stock",
        "delete",
        "set_types",
        "add_alias",
        "edit_alias",
        "remove_alias",
    ):
        with pytest.raises(Unauthorized):
            websocket(
                hass, connection, {"type": DOMAIN + "/panel", "action": action, "id": 2}
            )
    websocket_contents(hass, connection, dict(request, location="0" * 32))
    connection.send_error.assert_called_once_with(
        1, "not_found", "Location unavailable."
    )
    manager.options = {HOUSEHOLD_SCANS: False}
    with pytest.raises(Unauthorized):
        websocket_contents(hass, connection, request)
    assert manager.data == before


@pytest.mark.asyncio
async def test_deleted_label_cannot_show_catch_all_and_undo_restores_it():
    manager = Manager(AsyncMock(), None, {HOUSEHOLD_SCANS: True})
    hass = SimpleNamespace(data={DOMAIN: manager})
    await manager.command("Store keys in Rack A1", "demo")
    inv = Inventory(manager.data)
    label = inv.resolve("Rack A1")
    connection = Mock(user=User("Reader", Mock(), is_active=True))
    request = {"id": 1, "type": DOMAIN + "/contents", "location": label}
    deletion = websocket._ws_schema(
        {
            "id": 2,
            "type": DOMAIN + "/panel",
            "action": "delete",
            "fields": {
                "kind": "places",
                "identifier": inv.resolve("Rack"),
                "confirm_contents": True,
            },
            "revision": manager.data["revision"],
        }
    )
    with pytest.raises(Unauthorized):
        websocket(hass, connection, deletion)
    await manager.edit("delete", deletion["fields"], "panel", deletion["revision"])
    websocket_contents(hass, connection, request)
    connection.send_result.assert_not_called()
    connection.send_error.assert_called_once_with(
        1, "not_found", "Location unavailable."
    )
    await manager.command("undo", "panel")
    websocket_contents(hass, connection, request)
    connection.send_result.assert_called_once_with(1, inv.label_contents(label))


def test_item_panel_schema_validates_tags_and_stock_steps():
    def request(action, **fields):
        return websocket._ws_schema(
            {
                "id": 1,
                "type": DOMAIN + "/panel",
                "action": action,
                "fields": {"kind": "items", **fields},
                "revision": 3,
            }
        )

    request("save", tags=["Camping", "Prepping"], description="Spare batteries")
    with pytest.raises(vol.Invalid):
        request("save", description=["wrong type"])
    request("adjust_stock", operation="use", identifier="item", location_id="office")
    with pytest.raises(vol.Invalid):
        request("save", tags=[True])
    with pytest.raises(vol.Invalid):
        request("adjust_stock", operation="delete")
    with pytest.raises(vol.Invalid):
        request("adjust_stock", operation="use", quantity=10)
