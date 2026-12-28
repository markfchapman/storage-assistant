"""Tests using the real Home Assistant core classes in an isolated config directory."""

from types import MappingProxyType
from unittest.mock import AsyncMock

import pytest
from homeassistant import config_entries, loader
from homeassistant.components import conversation
from homeassistant.core import Context, HomeAssistant, SupportsResponse
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm as ai

from custom_components import storage_assistant as component
from custom_components.storage_assistant import config_flow, llm
from custom_components.storage_assistant.const import (
    AI_PERMISSIONS,
    DOMAIN,
    EXPOSE_CONSUMABLES,
    HOUSEHOLD_SCANS,
)
from custom_components.storage_assistant.conversation import StorageAgent

pytestmark = pytest.mark.asyncio


async def test_agent(tmp_path, monkeypatch):
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    await ar.async_load(hass)
    dr.async_setup(hass)
    await dr.async_load(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await hass.config_entries.async_initialize()
    await er.async_load(hass)
    monkeypatch.setattr(
        config_entries.ConfigEntries, "async_forward_entry_setups", AsyncMock()
    )
    monkeypatch.setattr(
        config_entries.ConfigEntries,
        "async_unload_platforms",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(component.panel_custom, "async_register_panel", AsyncMock())
    monkeypatch.setattr(component.frontend, "async_remove_panel", lambda *args: None)
    options = {"fallback": "conversation.openai", "allow_lookup": True}
    entry = config_entries.ConfigEntry(
        version=1,
        minor_version=1,
        source="user",
        domain=DOMAIN,
        title="Storage Assistant",
        data={},
        unique_id=None,
        discovery_keys=MappingProxyType({}),
        options=options,
        subentries_data=(),
    )
    try:
        defaults = config_flow.schema(hass, options)({})
        assert defaults == {
            HOUSEHOLD_SCANS: False,
            EXPOSE_CONSUMABLES: False,
            **dict.fromkeys(AI_PERMISSIONS, False),
            **options,
        }
        assert all(not config_flow.schema(hass, {})({})[k] for k in AI_PERMISSIONS)
        assert await component.async_setup_entry(hass, entry)
        assert (
            hass.services.supports_response(DOMAIN, "command") is SupportsResponse.ONLY
        )
        ctx = Context()
        result = await hass.services.async_call(
            DOMAIN,
            "command",
            {"text": "Store resistors in the shed"},
            blocking=True,
            return_response=True,
            context=ctx,
        )
        assert "shed" in result["speech"]
        assert result["continue_conversation"] is False
        agent = StorageAgent(entry)
        agent.hass = hass
        agent.entity_id = "conversation.storage_assistant"

        async def speak(sentence, session=None):
            return await agent.async_process(
                conversation.ConversationInput(
                    text=sentence,
                    context=ctx,
                    conversation_id=session,
                    device_id="kitchen",
                    satellite_id="assist_satellite.kitchen",
                    language="en",
                    agent_id=agent.entity_id,
                )
            )

        result = await speak("Store resistors in drawer D1")
        assert result.continue_conversation
        result = await speak("add", result.conversation_id)
        assert not result.continue_conversation
        assert "D1" in result.response.speech["plain"]["speech"]
        result = await speak("Start tidying drawer D2")
        assert result.continue_conversation
        result = await speak("screws and bolts", result.conversation_id)
        assert result.continue_conversation
        assert not (
            await speak("finished", result.conversation_id)
        ).continue_conversation

        fallback = AsyncMock(return_value=result)
        monkeypatch.setattr(conversation, "async_get_agent", lambda *a: object())
        monkeypatch.setattr(conversation, "async_converse", fallback)
        status = await speak("Storage Assistant status")
        assert "ready to store" in status.response.speech["plain"]["speech"]
        start = await speak("Can you add an item?")
        assert start.continue_conversation
        name = await speak("My spare keys", start.conversation_id)
        assert name.continue_conversation
        stored = await speak("In the hall drawer", name.conversation_id)
        assert (
            "Stored spare keys in hall drawer"
            in stored.response.speech["plain"]["speech"]
        )
        assert not stored.continue_conversation
        await speak("Undo that", stored.conversation_id)
        fallback.assert_not_awaited()
        await speak("What's the weather?")
        assert fallback.await_args.kwargs["agent_id"] == options["fallback"]
        assert fallback.await_args.kwargs["satellite_id"] == "assist_satellite.kitchen"

        context = ai.LLMContext(
            platform="openai_conversation",
            context=ctx,
            language="en",
            assistant="conversation",
            device_id=None,
            agent_id=options["fallback"],
        )
        tools = llm.async_get_tools(hass, context, ai.LLM_API_ASSIST)
        find = next(t for t in tools.tools if t.name == "storage_assistant__find")
        result = await find.async_call(
            hass,
            ai.ToolInput(
                tool_name="storage_assistant__find", tool_args={"item": "resistors"}
            ),
            context,
        )
        assert "shed" in result.data["result"] and "D1" in result.data["result"]
        context.agent_id = "conversation.other"
        assert not llm.async_get_tools(hass, context, ai.LLM_API_ASSIST)

        assert await component.async_unload_entry(hass, entry)
        assert not hass.services.has_service(DOMAIN, "command")
        assert await component.async_setup_entry(hass, entry)
        assert len(entry.runtime_data.data["items"]) == 3
    finally:
        await hass.async_stop()
