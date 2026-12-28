"""Assist agent for storage. Preserve the selected agent for ordinary requests."""

import re

from homeassistant.components import conversation
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import intent

from .const import TITLE

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([StorageAgent(entry)])


class StorageAgent(conversation.ConversationEntity):
    _attr_name = TITLE
    _attr_icon = "mdi:archive-marker-outline"
    _attr_supported_features = conversation.ConversationEntityFeature.CONTROL

    def __init__(self, entry):
        self.entry = entry
        self._attr_unique_id = entry.entry_id

    @property
    def supported_languages(self):
        return ["en"]

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        conversation.async_set_agent(self.hass, self.entry, self)

    async def async_will_remove_from_hass(self):
        conversation.async_unset_agent(self.hass, self.entry)
        await super().async_will_remove_from_hass()

    async def _async_handle_message(self, user_input, chat_log):
        manager = self.entry.runtime_data
        device = user_input.satellite_id or user_input.device_id
        owner = (user_input.context.user_id, device or chat_log.conversation_id)
        session = (owner, chat_log.conversation_id)
        area = None
        if (
            user_input.device_id
            and re.search(r"\b(?:here|this room)\b", user_input.text, re.I)
            and (source := dr.async_get(self.hass).async_get(user_input.device_id))
            and (area_id := dr.async_get_effective_area_id(self.hass, source))
            and (record := ar.async_get(self.hass).async_get_area(area_id))
        ):
            area = record.name
        reply = await manager.command(user_input.text, session, owner, area)
        if reply is None or (
            reply.unknown_item
            and not reply.follow_up
            and manager.options.get("allow_lookup")
            and manager.options.get("fallback") != conversation.HOME_ASSISTANT_AGENT
        ):
            fallback = manager.options.get(
                "fallback", conversation.HOME_ASSISTANT_AGENT
            )
            agent = conversation.async_get_agent(self.hass, fallback)
            if agent is not None and agent is not self:
                return await conversation.async_converse(
                    hass=self.hass,
                    text=user_input.text,
                    conversation_id=chat_log.conversation_id,
                    context=user_input.context,
                    language=user_input.language,
                    agent_id=fallback,
                    device_id=user_input.device_id,
                    satellite_id=user_input.satellite_id,
                    extra_system_prompt=user_input.extra_system_prompt,
                )
            speech = (
                reply.text
                if reply
                else "Your other conversation agent is unavailable. Check Storage Assistant settings."
            )
        else:
            speech = reply.text
        response = intent.IntentResponse(language=user_input.language)
        response.async_set_speech(speech)
        chat_log.async_add_assistant_content_without_tools(
            conversation.AssistantContent(agent_id=self.entity_id, content=speech)
        )
        return conversation.ConversationResult(
            response=response,
            conversation_id=chat_log.conversation_id,
            continue_conversation=bool(reply and reply.follow_up),
        )
