# SPDX-FileCopyrightText: 2026 Mark Chapman
# SPDX-License-Identifier: Apache-2.0
"""Storage Assistant for Home Assistant."""

from pathlib import Path

import probatio as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from .const import DOMAIN, EXPOSE_CONSUMABLES, HOUSEHOLD_SCANS, PANEL, TITLE, VERSION
from .dashboard import websocket_stock
from .inventory import Inventory, Problem
from .manager import Manager, track_stock
from .stock_alerts import register_alerts, shopping_entity

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

ASSETS = "/storage_assistant_assets"
MODULE = f"{ASSETS}/panel.js"
PLATFORMS = [Platform.CONVERSATION, Platform.SENSOR]


async def async_setup(hass, config):
    # Routes and WebSocket commands live for the lifetime of the integration.
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                f"{ASSETS}/{name}", str(Path(__file__).with_name(name)), False
            )
            for name in (
                "panel.js",
                "labels.js",
                "uqr.js",
                "consumables-card.yaml",
                "consumables-card.js",
            )
        ]
    )
    websocket_api.async_register_command(hass, websocket)
    websocket_api.async_register_command(hass, websocket_contents)
    websocket_api.async_register_command(hass, websocket_stock)
    frontend.add_extra_js_url(hass, f"{ASSETS}/consumables-card.js?v={VERSION}")
    return True


async def async_setup_entry(hass, entry):
    store = Store(
        hass, 1, DOMAIN, private=True, atomic_writes=True, serialize_in_event_loop=False
    )
    manager = Manager(store, await store.async_load(), entry.options)
    # Save opening balances on upgrade, even if nobody edits the inventory today.
    if track_stock(manager.data):
        await store.async_save(manager.data)
    entry.runtime_data = manager
    register_alerts(hass, entry, manager)
    registry = ar.async_get(hass)

    async def sync_rooms(event=None):
        await manager.sync_areas(
            {
                area.id: (area.name, sorted(area.aliases))
                for area in registry.async_list_areas()
            }
        )

    entry.async_on_unload(
        hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, sync_rooms)
    )
    await sync_rooms()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL,
        webcomponent_name="storage-assistant-panel",
        sidebar_title=TITLE,
        sidebar_icon="mdi:archive-marker-outline",
        module_url=f"{MODULE}?v={VERSION}",
        # Keep existing printed URLs. The management command requires admin in both modes.
        require_admin=manager.options.get(HOUSEHOLD_SCANS) is not True,
    )
    hass.data[DOMAIN] = manager

    async def handle_command(call):
        user = call.context.user_id
        session = ("action", user, call.data["session"])
        reply = await manager.command(call.data["text"], session)
        if reply is None:
            raise ServiceValidationError("Unrecognised storage command")
        return {"speech": reply.text, "continue_conversation": reply.follow_up}

    hass.services.async_register(
        DOMAIN,
        "command",
        handle_command,
        schema=vol.Schema(
            {vol.Required("text"): str, vol.Optional("session", default="default"): str}
        ),
        supports_response=SupportsResponse.ONLY,
    )
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    hass.services.async_remove(DOMAIN, "command")
    frontend.async_remove_panel(hass, PANEL)
    hass.data.pop(DOMAIN, None)
    return True


@websocket_api.websocket_command(
    {
        vol.Required("type"): DOMAIN + "/contents",
        vol.Required("location"): vol.All(str, vol.Match(r"^[0-9a-f]{32}\Z")),
    }
)
@callback
def websocket_contents(hass, connection, msg):
    """Return a read-only snapshot for one printed location, never the backing store."""
    user = connection.user
    manager = hass.data.get(DOMAIN)
    if (
        user is None
        or not user.is_active
        or (
            not user.is_admin
            and (manager is None or manager.options.get(HOUSEHOLD_SCANS) is not True)
        )
    ):
        raise Unauthorized
    if manager is None:
        connection.send_error(
            msg["id"], "not_loaded", "Storage Assistant isn't loaded."
        )
        return
    inv = Inventory(manager.data)
    location = msg["location"]
    if location not in inv.places:
        connection.send_error(msg["id"], "not_found", "Location unavailable.")
        return
    connection.send_result(msg["id"], inv.label_contents(location))


_FIELDS = {
    vol.Required("kind"): vol.In(["items", "places"]),
    vol.Optional("identifier"): str,
    vol.Optional("confirm_contents"): bool,
    vol.Optional("name"): str,
    vol.Optional("parent"): str,
    vol.Optional("photo"): str,
    vol.Optional("description"): str,
    vol.Optional("aliases"): [str],
    vol.Optional("display_alias"): str,
    vol.Optional("tags"): [str],
    vol.Optional("location_id"): str,
    vol.Optional("operation"): vol.In(["use", "restock"]),
    vol.Optional("alias"): str,
    vol.Optional("rows"): int,
    vol.Optional("columns"): int,
    vol.Optional("letters_across"): bool,
    vol.Optional("compartment_label"): str,
    vol.Optional("compartment_labels"): {str: str},
    vol.Optional("consumable"): bool,
    vol.Optional("unit"): str,
    vol.Optional("minimum"): int,
    vol.Optional("shopping"): bool,
    vol.Optional("notify"): bool,
    vol.Optional("spots"): [
        {
            vol.Required("at"): str,
            vol.Required("home"): str,
            vol.Required("qty"): vol.Any(None, int),
        }
    ],
}


@websocket_api.websocket_command(
    {
        vol.Required("type"): DOMAIN + "/panel",
        vol.Required("action"): vol.In(
            [
                "list",
                "stock_history",
                "export",
                "command",
                "delete",
                "save",
                "adjust_stock",
                "set_types",
                "add_alias",
                "edit_alias",
                "remove_alias",
            ]
        ),
        vol.Optional("text"): str,
        vol.Optional("fields"): _FIELDS,
        vol.Optional("revision", default=-1): int,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket(hass, connection, msg):
    manager = hass.data.get(DOMAIN)
    if manager is None:
        connection.send_error(
            msg["id"], "not_loaded", "Storage Assistant isn't loaded."
        )
        return
    action = msg["action"]
    owner = ("panel", connection.user.id)
    result = {}
    try:
        if action == "export":
            connection.send_result(msg["id"], {"snapshot": manager.data})
            return
        if action == "stock_history":
            iid = msg["fields"]["identifier"]
            if not manager.data["items"].get(iid, {}).get("consumable"):
                raise Problem("Choose a consumable to view its history.")
            connection.send_result(
                msg["id"],
                {"points": manager.data.get("stock_history", {}).get(iid, [])},
            )
            return
        if action == "command":
            reply = await manager.command(msg["text"], (owner, id(connection)), owner)
            if reply is None:
                raise Problem("Try a storage command such as Find batteries.")
            result = {"speech": reply.text, "follow": reply.follow_up}
        elif action != "list":
            result["speech"] = await manager.edit(
                action, msg["fields"], owner, msg["revision"]
            )
        if action != "list" or msg["revision"] != manager.data["revision"]:
            # Keep long time series out of normal inventory refreshes.
            result["inventory"] = {
                k: v for k, v in manager.data.items() if k != "stock_history"
            }
            result["expose_consumables"] = (
                manager.options.get(EXPOSE_CONSUMABLES) is True
            )
            result["shopping_available"] = shopping_entity(hass) is not None
            result["household_scans"] = manager.options.get(HOUSEHOLD_SCANS) is True
        connection.send_result(msg["id"], result)
    except (Problem, KeyError) as err:
        connection.send_error(msg["id"], "invalid_request", str(err))
