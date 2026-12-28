"""Optional Home Assistant actions after a successful inventory save."""

import asyncio
import logging

from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .inventory import is_low, key, stock_total

_LOGGER = logging.getLogger(__name__)


def shopping_entity(hass):
    """Resolve only HA's built-in list, even if the household renamed it."""
    if not all(
        hass.services.has_service("todo", action)
        for action in ("get_items", "add_item")
    ):
        return None
    for config in hass.config_entries.async_entries("shopping_list"):
        entity_id = er.async_get(hass).async_get_entity_id(
            "todo", "shopping_list", config.entry_id
        )
        if (
            entity_id
            and hass.states.get(entity_id)
            and not hass.states.is_state(entity_id, "unavailable")
        ):
            return entity_id
    return None


async def add_to_list(hass, name):
    entity_id = shopping_entity(hass)
    if not entity_id:
        _LOGGER.warning("Shopping List unavailable. Low stock was saved locally")
        return
    response = await hass.services.async_call(
        "todo",
        "get_items",
        {"entity_id": entity_id, "status": ["needs_action"]},
        blocking=True,
        return_response=True,
    )
    if any(key(row["summary"]) == key(name) for row in response[entity_id]["items"]):
        return
    await hass.services.async_call(
        "todo", "add_item", {"entity_id": entity_id, "item": name}, blocking=True
    )


async def notify(hass, iid, item):
    data = {"notification_id": f"{DOMAIN}_low_{iid}"}
    action = "dismiss"
    if item:
        action = "create"
        data.update(
            title=f"Low stock · {item['name']}",
            message=f"{stock_total(item)} remaining. Open Storage Assistant to review supplies.",
        )
    await hass.services.async_call(
        "persistent_notification", action, data, blocking=True
    )


def register_alerts(hass, entry, manager):
    """Run opt-in effects outside the inventory lock, in commit order."""
    lock = asyncio.Lock()

    async def deliver(actions):
        async with lock:
            for action, args in actions:
                try:
                    await action(hass, *args)
                except Exception:
                    _LOGGER.exception("Stock saved but %s failed", action.__name__)

    def changed(before, after):
        actions = []
        for iid in before.keys() | after.keys():
            old, item = before.get(iid, {}), after.get(iid, {})
            if old == item:
                continue
            was_low, low = is_low(old), is_low(item)
            if low and item.get("shopping") and not (was_low and old.get("shopping")):
                actions.append((add_to_list, (item["name"],)))
            if low and item.get("notify"):
                if (
                    not was_low
                    or not old.get("notify")
                    or old["name"] != item["name"]
                    or stock_total(old) != stock_total(item)
                ):
                    actions.append((notify, (iid, item)))
            elif was_low and old.get("notify"):
                actions.append((notify, (iid, None)))
        if actions:
            entry.async_create_task(
                hass, deliver(actions), "Storage Assistant stock alerts"
            )

    manager.listeners.add(changed)
    entry.async_on_unload(lambda: manager.listeners.discard(changed))
