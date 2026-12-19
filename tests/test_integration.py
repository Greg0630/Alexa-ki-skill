"""Test in einem echten (Test-)Home-Assistant: Einrichtung und HTTP-Endpunkt."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.intent import IntentResponseType
from homeassistant.setup import async_setup_component

import custom_components.alexa_ki as ak
from custom_components.alexa_ki.const import (
    API_PATH,
    CONF_AGENT_ID,
    CONF_NOTIFY,
    CONF_SKILL_ID,
    DOMAIN,
)

SKILL = "amzn1.ask.skill.1234"
AGENT = "conversation.alexa_ki"


async def _setup(hass: HomeAssistant):
    assert await async_setup_component(hass, "homeassistant", {})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    bad = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SKILL_ID: "falsch", CONF_AGENT_ID: AGENT}
    )
    assert bad["errors"] == {CONF_SKILL_ID: "invalid_skill_id"}
    done = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SKILL_ID: f" {SKILL} ", CONF_AGENT_ID: AGENT}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["data"][CONF_SKILL_ID] == SKILL
    await hass.async_block_till_done()


async def test_endpoint_without_signature_is_rejected(hass, hass_client_no_auth):
    await _setup(hass)
    client = await hass_client_no_auth()
    resp = await client.post(API_PATH, json={"request": {"type": "LaunchRequest"}})
    assert resp.status == 400


async def test_endpoint_malformed_body_is_400(hass, hass_client_no_auth):
    await _setup(hass)
    client = await hass_client_no_auth()
    for body in ("[]", '{"request": "x"}', "kein json", '{"context": {"System": null}}'):
        resp = await client.post(API_PATH, data=body)
        assert resp.status == 400, body


async def test_endpoint_answers_question(hass, hass_client_no_auth):
    await _setup(hass)
    client = await hass_client_no_auth()
    answer = SimpleNamespace(
        response=SimpleNamespace(
            speech={"plain": {"speech": "Die Zugspitze ist 2962 Meter hoch."}},
            response_type=IntentResponseType.QUERY_ANSWER,
        ),
        conversation_id="c1",
    )
    payload = {
        "session": {"attributes": {}},
        "request": {
            "type": "IntentRequest",
            "intent": {"name": "FrageIntent", "slots": {"frage": {"value": "wie hoch ist die zugspitze"}}},
        },
    }
    with (
        patch.object(ak.AlexaKiView, "_verify", AsyncMock()),
        patch.object(ak.conversation, "async_converse", AsyncMock(return_value=answer)),
    ):
        resp = await client.post(API_PATH, json=payload)
    assert resp.status == 200
    body = await resp.json()
    assert body["response"]["outputSpeech"]["text"] == "Die Zugspitze ist 2962 Meter hoch."
    assert body["sessionAttributes"]["conversation_id"] == "c1"
    assert body["sessionAttributes"]["last_answer"] == "Die Zugspitze ist 2962 Meter hoch."


async def test_second_entry_not_allowed(hass):
    await _setup(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT


async def test_unload_returns_503(hass, hass_client_no_auth):
    await _setup(hass)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_unload(entry.entry_id)
    client = await hass_client_no_auth()
    resp = await client.post(API_PATH, json={})
    assert resp.status == 503


async def test_options_set_and_clear_phone(hass):
    await _setup(hass)
    hass.services.async_register("notify", "mobile_app_pixel", AsyncMock())
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    form = await hass.config_entries.options.async_init(entry.entry_id)
    options = form["data_schema"].schema[CONF_NOTIFY].config["options"]
    assert {"value": "mobile_app_pixel", "label": "pixel"} in options
    bad = await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_SKILL_ID: SKILL, CONF_AGENT_ID: AGENT, CONF_NOTIFY: "mobile_app_pixle"}
    )
    assert bad["errors"] == {CONF_NOTIFY: "unknown_phone"}
    await hass.config_entries.options.async_configure(
        form["flow_id"],
        {CONF_SKILL_ID: SKILL, CONF_AGENT_ID: AGENT, CONF_NOTIFY: "notify.mobile_app_pixel"},
    )
    await hass.async_block_till_done()
    assert entry.data[CONF_NOTIFY] == "mobile_app_pixel"

    form = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_SKILL_ID: SKILL, CONF_AGENT_ID: AGENT}
    )
    await hass.async_block_till_done()
    assert CONF_NOTIFY not in entry.data
