"""Tests für den Endpunkt: Ablauf eines Gesprächs mit gefälschtem Agenten."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from homeassistant.helpers.http import KEY_HASS
from homeassistant.helpers.intent import IntentResponseType

import custom_components.alexa_ki as ak
from custom_components.alexa_ki import verify
from custom_components.alexa_ki.const import CONF_AGENT_ID, CONF_SKILL_ID, DOMAIN

SKILL = "amzn1.ask.skill.test"
AGENT = "conversation.alexa_ki"


class FakeRequest:
    def __init__(self, hass, payload):
        self.app = {KEY_HASS: hass}
        self.headers = {}
        self._body = json.dumps(payload).encode()

    async def read(self):
        return self._body


def _hass(with_entry=True):
    data = {"roots": [], "certs": {}}
    if with_entry:
        data["entry"] = SimpleNamespace(data={CONF_SKILL_ID: SKILL, CONF_AGENT_ID: AGENT})
    return SimpleNamespace(data={DOMAIN: data})


def _payload(request, attributes=None):
    return {
        "version": "1.0",
        "session": {"attributes": attributes or {}, "application": {"applicationId": SKILL}},
        "request": request,
    }


def _question(text, attributes=None):
    return _payload(
        {
            "type": "IntentRequest",
            "intent": {"name": "FrageIntent", "slots": {"frage": {"name": "frage", "value": text}}},
        },
        attributes,
    )


def _result(speech, conv_id="c1", error=False):
    response = SimpleNamespace(
        speech={"plain": {"speech": speech}},
        response_type=IntentResponseType.ERROR if error else IntentResponseType.QUERY_ANSWER,
    )
    return SimpleNamespace(response=response, conversation_id=conv_id)


async def _post(hass, payload, verified=True):
    view = ak.AlexaKiView()
    with patch.object(
        ak.AlexaKiView,
        "_verify",
        AsyncMock(side_effect=None if verified else verify.VerificationError("x")),
    ):
        resp = await view.post(FakeRequest(hass, payload))
    body = json.loads(resp.body) if resp.status == 200 else None
    return resp.status, body


def _speech(body):
    return body["response"].get("outputSpeech", {}).get("text")


@pytest.mark.asyncio
async def test_launch_says_ok_and_listens():
    status, body = await _post(_hass(), _payload({"type": "LaunchRequest"}))
    assert status == 200
    assert _speech(body) == "O.k."
    assert body["response"]["shouldEndSession"] is False
    assert "reprompt" not in body["response"]


@pytest.mark.asyncio
async def test_unverified_rejected():
    status, _ = await _post(_hass(), _payload({"type": "LaunchRequest"}), verified=False)
    assert status == 400


@pytest.mark.asyncio
async def test_not_set_up_returns_503():
    status, _ = await _post(_hass(with_entry=False), _payload({"type": "LaunchRequest"}))
    assert status == 503


@pytest.mark.asyncio
async def test_question_and_follow_up_keep_conversation():
    converse = AsyncMock(return_value=_result("Die Zugspitze ist 2962 Meter hoch.", "conv-42"))
    with patch.object(ak.conversation, "async_converse", converse):
        _, body = await _post(_hass(), _question("wie hoch ist die zugspitze"))
        assert _speech(body) == "Die Zugspitze ist 2962 Meter hoch."
        assert body["response"]["shouldEndSession"] is False
        assert body["sessionAttributes"]["conversation_id"] == "conv-42"
        assert converse.call_args.args[2] is None
        assert converse.call_args.kwargs["agent_id"] == AGENT
        assert converse.call_args.kwargs["language"] == "de"

        await _post(_hass(), _question("und wie lange zu fuß", body["sessionAttributes"]))
        assert converse.call_args.args[2] == "conv-42"


@pytest.mark.asyncio
async def test_long_answer_is_shortened():
    long = "Das ist ein Satz mit etwas Inhalt. " * 30
    with patch.object(ak.conversation, "async_converse", AsyncMock(return_value=_result(long))):
        _, short = await _post(_hass(), _question("erzähl was"))
        _, detail = await _post(_hass(), _question("erklär das ausführlich"))
    assert len(_speech(short)) <= 350
    assert 350 < len(_speech(detail)) <= 650
    assert _speech(short).endswith(".")


@pytest.mark.asyncio
async def test_goodbye_ends_without_calling_agent():
    converse = AsyncMock()
    with patch.object(ak.conversation, "async_converse", converse):
        _, body = await _post(_hass(), _question("danke"))
    assert body["response"]["shouldEndSession"] is True
    converse.assert_not_called()


@pytest.mark.asyncio
async def test_stop_intent_ends():
    _, body = await _post(_hass(), _payload({"type": "IntentRequest", "intent": {"name": "AMAZON.StopIntent"}}))
    assert body["response"]["shouldEndSession"] is True


@pytest.mark.asyncio
async def test_agent_error_keeps_session_open():
    with patch.object(
        ak.conversation, "async_converse", AsyncMock(return_value=_result("429 quota", error=True))
    ):
        _, body = await _post(_hass(), _question("hallo", {"conversation_id": "c9"}))
    assert _speech(body) == "Das hat nicht geklappt, frag bitte nochmal."
    assert body["response"]["shouldEndSession"] is False
    assert body["sessionAttributes"]["conversation_id"] == "c9"


@pytest.mark.asyncio
async def test_slow_agent_times_out():
    async def slow(*args, **kwargs):
        await asyncio.sleep(10)

    with (
        patch.object(ak, "REQUEST_BUDGET", 0.05),
        patch.object(ak, "MIN_AGENT_TIME", 0.05),
        patch.object(ak.conversation, "async_converse", slow),
    ):
        _, body = await _post(_hass(), _question("hallo"))
    assert _speech(body) == "Das hat nicht geklappt, frag bitte nochmal."


@pytest.mark.asyncio
async def test_slow_verification_shortens_agent_time():
    """Zertifikatsabruf und KI teilen sich ein Zeitbudget."""

    async def slow_verify(*args, **kwargs):
        await asyncio.sleep(0.25)

    async def agent(*args, **kwargs):
        await asyncio.sleep(0.2)
        return _result("zu spät")

    view = ak.AlexaKiView()
    with (
        patch.object(ak, "REQUEST_BUDGET", 0.3),
        patch.object(ak, "MIN_AGENT_TIME", 0.01),
        patch.object(ak.AlexaKiView, "_verify", slow_verify),
        patch.object(ak.conversation, "async_converse", agent),
    ):
        resp = await view.post(FakeRequest(_hass(), _question("hallo")))
    assert _speech(json.loads(resp.body)) == "Das hat nicht geklappt, frag bitte nochmal."


@pytest.mark.asyncio
async def test_session_ended_has_no_speech():
    _, body = await _post(_hass(), _payload({"type": "SessionEndedRequest"}))
    assert "outputSpeech" not in body["response"]
