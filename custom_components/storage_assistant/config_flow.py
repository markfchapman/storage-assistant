"""One household, one inventory. Select the existing non-storage agent."""

import probatio as vol
from homeassistant import config_entries
from homeassistant.components import conversation
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import AI_PERMISSIONS, DOMAIN, EXPOSE_CONSUMABLES, HOUSEHOLD_SCANS, TITLE


def schema(hass, options):
    default = conversation.HOME_ASSISTANT_AGENT
    choices = {default: "Home Assistant"}
    for state in hass.states.async_all("conversation"):
        entity = conversation.async_get_agent(hass, state.entity_id)
        if entity and entity.platform.platform_name != DOMAIN:
            choices[state.entity_id] = state.name
    selected = options.get("fallback", default)
    choices.setdefault(selected, selected)
    return vol.Schema(
        {
            vol.Required(
                HOUSEHOLD_SCANS, default=options.get(HOUSEHOLD_SCANS, False)
            ): bool,
            vol.Required(
                EXPOSE_CONSUMABLES, default=options.get(EXPOSE_CONSUMABLES, False)
            ): bool,
            vol.Required("fallback", default=selected): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[{"value": k, "label": v} for k, v in choices.items()],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            **{
                vol.Required(permission, default=options.get(permission, False)): bool
                for permission in AI_PERMISSIONS
            },
        }
    )


class StorageFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={}, options=user_input)
        return self.async_show_form(step_id="user", data_schema=schema(self.hass, {}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return StorageOptions()


class StorageOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init", data_schema=schema(self.hass, self.config_entry.options)
        )
