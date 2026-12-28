"""Start HA in a throwaway config without opening an HTTP listener."""

import shutil
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from homeassistant import bootstrap, loader
from homeassistant.components import conversation, llm
from homeassistant.components.http import HomeAssistantHTTP
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import llm as llm_helpers
from homeassistant.setup import async_setup_component

from custom_components.storage_assistant.config_flow import schema


@pytest.mark.asyncio
async def test_config_flow_and_agent(tmp_path, monkeypatch):
    # Load just our frontend and conversation dependencies. No device discovery,
    # microphone or background default integrations in this test.
    monkeypatch.setattr(
        bootstrap,
        "DEFAULT_INTEGRATIONS",
        {"frontend", "conversation", "brands", "network"},
    )
    monkeypatch.setattr(HomeAssistantHTTP, "async_bind", AsyncMock())
    monkeypatch.setattr(HomeAssistantHTTP, "start", AsyncMock())
    shutil.copytree(
        Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components"
    )
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    try:
        assert await bootstrap.async_from_config_dict(
            {
                "homeassistant": {
                    "name": "Test",
                    "country": "GB",
                    "time_zone": "Europe/London",
                }
            },
            hass,
        )
        assert await async_setup_component(hass, "conversation", {})
        flow = hass.config_entries.flow
        form = await flow.async_init("storage_assistant", context={"source": "user"})
        assert form["type"] == "form", form
        created = await flow.async_configure(
            form["flow_id"],
            user_input={
                "fallback": "conversation.home_assistant",
                "allow_lookup": False,
            },
        )
        assert created["type"] == "create_entry", created
        entry = created["result"]
        await hass.async_block_till_done()
        assert entry.state.value == "loaded", entry.reason

        async def speak(text, session=None):
            return await conversation.async_converse(
                hass,
                text,
                session,
                Context(),
                language="en",
                agent_id="conversation.storage_assistant",
                device_id="speaker",
            )

        assert (
            "D1"
            in (await speak("Store resistors in Kallax drawer D1")).response.speech[
                "plain"
            ]["speech"]
        )
        question = await speak("Store resistors in drawer D2")
        assert question.continue_conversation
        assert (
            "D2"
            in (await speak("add", question.conversation_id)).response.speech["plain"][
                "speech"
            ]
        )
        assert schema(hass, entry.options)({}) == dict(entry.options)
        fallback = await speak("Turn on the missing light")
        assert fallback.response.speech
        opt = await hass.config_entries.options.async_init(entry.entry_id)
        assert opt["type"] == "form"
        # Check the tool platform is discovered by Home Assistant, not just importable.
        manager = entry.runtime_data
        old = manager.options
        manager.options = {"allow_lookup": True, "fallback": "conversation.test"}
        tools = await llm.async_get_tools(
            hass,
            llm_helpers.LLMContext(
                platform="openai_conversation",
                context=Context(),
                language="en",
                assistant="conversation",
                device_id=None,
                agent_id="conversation.test",
            ),
            llm_helpers.LLM_API_ASSIST,
        )
        assert any(t.name == "storage_assistant__find" for t in tools.tools)
        manager.options = old
        assert await hass.config_entries.async_reload(entry.entry_id)
        result = (await speak("Find resistors")).response.speech["plain"]["speech"]
        assert "D1" in result and "D2" in result
        assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        await hass.async_stop()
