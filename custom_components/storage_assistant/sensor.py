"""Low-stock count and optional per-consumable quantity sensors."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, EXPOSE_CONSUMABLES
from .inventory import is_low, stock_total

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    manager = entry.runtime_data
    registry = er.async_get(hass)
    prefix = f"{entry.entry_id}_consumable_"
    enabled = entry.options.get(EXPOSE_CONSUMABLES) is True
    items = manager.data["items"]
    # Unloading a platform by itself leaves unavailable entities in the registry.
    # Clean up only this entry's consumables, including any disabled by the user.
    for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            registered.domain == "sensor"
            and registered.platform == DOMAIN
            and registered.unique_id.startswith(prefix)
        ):
            iid = registered.unique_id.removeprefix(prefix)
            if not enabled or not items.get(iid, {}).get("consumable"):
                registry.async_remove(registered.entity_id)

    async_add_entities([LowStockSensor(entry)])
    if not enabled:
        return

    sensors = {}

    @callback
    def sync(before, after):
        additions = []
        for iid in sensors.keys() - after.keys():
            remove(iid)
        for iid, item in after.items():
            if not item.get("consumable"):
                if iid in sensors:
                    remove(iid)
            elif iid not in sensors:
                sensor = sensors[iid] = ConsumableSensor(prefix + iid, item)
                additions.append(sensor)
            elif before.get(iid) != item:
                sensors[iid].update_stock(item)
        if additions:
            async_add_entities(additions)

    def remove(iid):
        sensor = sensors.pop(iid)
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, sensor.unique_id)
        if entity_id:
            registry.async_remove(entity_id)

    sync({}, items)
    manager.listeners.add(sync)
    entry.async_on_unload(lambda: manager.listeners.discard(sync))


class ConsumableSensor(SensorEntity):
    """The item ID stays stable across renames and moves. Only publish totals."""

    _attr_should_poll = False
    _attr_icon = "mdi:package-variant-closed"
    _active = False

    def __init__(self, unique_id, item):
        self._attr_unique_id = unique_id
        self.update_stock(item)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self._active = True

    async def async_will_remove_from_hass(self):
        self._active = False
        await super().async_will_remove_from_hass()

    @callback
    def update_stock(self, item):
        self._attr_name = f"Storage Assistant {item['name']}"
        self._attr_native_value = stock_total(item)
        self._attr_native_unit_of_measurement = item.get("unit") or None
        self._attr_extra_state_attributes = {
            "storage_assistant_consumable": True,
            "item_name": item["name"],
            "reorder_level": item.get("minimum", 0),
            "low_stock": is_low(item),
        }
        if self._active:
            self.async_write_ha_state()


class LowStockSensor(SensorEntity):
    _attr_name = "Storage Assistant low stock"
    _attr_icon = "mdi:package-variant-closed-alert"
    _attr_should_poll = False

    def __init__(self, entry):
        self._attr_unique_id = f"{entry.entry_id}_low_stock"
        self._manager = entry.runtime_data

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self._manager.listeners.add(self._changed)
        self.async_on_remove(lambda: self._manager.listeners.discard(self._changed))

    @property
    def native_value(self):
        return sum(is_low(item) for item in self._manager.data["items"].values())

    @callback
    def _changed(self, before, after):
        self.async_write_ha_state()
