"""A count for household automations without publishing inventory details."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import callback

from .inventory import is_low

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([LowStockSensor(entry)])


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
