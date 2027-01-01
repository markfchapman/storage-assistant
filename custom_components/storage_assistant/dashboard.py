"""Bounded dashboard operations for exposed stock sensors."""


import probatio as vol
from homeassistant.components import websocket_api
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, EXPOSE_CONSUMABLES
from .inventory import Inventory, Problem, stock_total


@websocket_api.websocket_command(
    {
        vol.Required("type"): DOMAIN + "/stock",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("operation"): vol.In(["use", "restock"]),
        vol.Optional("location_id"): vol.All(str, vol.Match(r"^[0-9a-f]{32}\Z")),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_stock(hass, connection, msg):
    """Resolve the sensor on the server. Never accept a total or a free-text command."""
    manager = hass.data.get(DOMAIN)
    if not connection.user.is_active:
        raise Unauthorized
    if manager is None or manager.options.get(EXPOSE_CONSUMABLES) is not True:
        connection.send_error(msg["id"], "not_loaded", "Consumable sensors are off.")
        return
    try:
        async with manager.lock:
            entity_id = msg["entity_id"]
            entry = er.async_get(hass).async_get(entity_id)
            state = hass.states.get(entity_id)
            if (
                hass.data.get(DOMAIN) is not manager
                or not entry
                or entry.platform != DOMAIN
                or entry.domain != "sensor"
                or not entry.config_entry_id
                or not entry.unique_id.startswith(
                    f"{entry.config_entry_id}_consumable_"
                )
                or not state
                or state.state in ("unknown", "unavailable")
                or state.attributes.get("storage_assistant_consumable") is not True
            ):
                raise Problem(
                    "This stock sensor is unavailable. Refresh the dashboard."
                )
            iid = entry.unique_id.removeprefix(f"{entry.config_entry_id}_consumable_")
            draft = manager.draft()
            inv = Inventory(draft)
            item = inv.items.get(iid)
            if not item or not item.get("consumable"):
                raise Problem("This item is no longer a consumable.")
            spots = item["spots"]
            if location := msg.get("location_id"):
                spots = [s for s in spots if s["at"] == location]
                if len(spots) != 1:
                    raise Problem("That location changed. Choose the item again.")
            if len(spots) != 1:
                connection.send_result(
                    msg["id"],
                    {
                        "locations": [
                            {"id": s["at"], "name": inv.path(s["at"]), "qty": s["qty"]}
                            for s in spots
                        ]
                    },
                )
                return
            message = inv.adjust_stock(item, spots[0], msg["operation"], 1)
            await manager.commit(
                draft, message, ("panel", connection.user.id), inv.stock_operation
            )
            connection.send_result(msg["id"], {"total": stock_total(item)})
    except Problem as exc:
        connection.send_error(msg["id"], "invalid_request", str(exc))
