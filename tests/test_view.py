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
from custom_components.alexa_ki.const import CONF_AGENT_ID, CONF_NOTIFY, CONF_SKILL_ID, DOMAIN
from homeassistant.exceptions import ServiceNotFound

SKILL = "amzn1.ask.skill.test"
AGENT = "conversation.alexa_ki"


class FakeRequest:
    def __init__(self, hass, payload):
        self.app = {KEY_HASS: hass}
        self.headers = {}
        self._body = json.dumps(payload).encode()

    async def read(self):
        return self._body


def _hass(with_entry=True, phone="mobile_app_pixel", call=None):
    data = {"roots": [], "certs": {}}
    if with_entry:
        entry_data = {CONF_SKILL_ID: SKILL, CONF_AGENT_ID: AGENT}
        if phone:
            entry_data[CONF_NOTIFY] = phone
        data["entry"] = SimpleNamespace(data=entry_data)
    services = SimpleNamespace(async_call=call or AsyncMock())
    return SimpleNamespace(data={DOMAIN: data}, services=services)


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


LONG = "Das ist ein Satz mit etwas Inhalt. " * 30


@pytest.mark.asyncio
async def test_continue_reads_rest_without_agent():
    converse = AsyncMock(return_value=_result(LONG))
    with patch.object(ak.conversation, "async_converse", converse):
        _, first = await _post(_hass(), _question("erzähl was"))
        _, second = await _post(_hass(), _question("weiter", first["sessionAttributes"]))
    assert converse.call_count == 1
    assert _speech(second).startswith("Das ist ein Satz")
    assert len(first["sessionAttributes"]["rest"]) > len(second["sessionAttributes"]["rest"])
    assert second["response"]["shouldEndSession"] is False


@pytest.mark.asyncio
async def test_continue_without_rest_asks_agent():
    converse = AsyncMock(return_value=_result("Noch mehr Wissen."))
    with patch.object(ak.conversation, "async_converse", converse):
        _, body = await _post(_hass(), _question("weiter", {"conversation_id": "c1", "rest": ""}))
    assert converse.call_args.args[1] == "Erzähl weiter."
    assert converse.call_args.args[2] == "c1"
    assert _speech(body) == "Noch mehr Wissen."


@pytest.mark.asyncio
async def test_send_pushes_full_answer_to_phone():
    call = AsyncMock()
    with patch.object(ak.conversation, "async_converse", AsyncMock(return_value=_result(LONG))):
        _, first = await _post(_hass(call=call), _question("erzähl was"))
        _, sent = await _post(_hass(call=call), _question("schick mir das", first["sessionAttributes"]))
    assert _speech(sent) == "Ist auf deinem Handy."
    domain, service, data = call.call_args.args
    assert (domain, service) == ("notify", "mobile_app_pixel")
    assert data["message"].startswith("erzähl was\n\n")
    assert LONG.strip() in data["message"]
    assert sent["response"]["shouldEndSession"] is False


@pytest.mark.asyncio
async def test_send_without_phone_or_answer():
    _, body = await _post(_hass(phone=None), _question("schick mir das", {"last_answer": "x"}))
    assert _speech(body) == "Dafür ist noch kein Handy eingestellt."
    _, body = await _post(_hass(), _question("schick mir das"))
    assert _speech(body) == "Es gibt noch keine Antwort zum Schicken."


@pytest.mark.asyncio
async def test_send_failure_is_announced():
    call = AsyncMock(side_effect=ServiceNotFound("notify", "mobile_app_pixel"))
    _, body = await _post(_hass(call=call), _question("schick mir das", {"last_answer": "x"}))
    assert _speech(body) == "Das Schicken hat nicht geklappt."
    assert body["response"]["shouldEndSession"] is False


@pytest.mark.asyncio
async def test_error_forgets_previous_answer():
    old = {"conversation_id": "c1", "rest": "alter Rest", "last_answer": "alt", "last_question": "a"}
    with patch.object(
        ak.conversation, "async_converse", AsyncMock(return_value=_result("x", error=True))
    ):
        _, body = await _post(_hass(), _question("neue frage", old))
    assert body["sessionAttributes"] == {"conversation_id": "c1"}


@pytest.mark.asyncio
async def test_stored_answer_is_cut_at_word():
    huge = "Wort " * 1000
    with patch.object(ak.conversation, "async_converse", AsyncMock(return_value=_result(huge))):
        _, body = await _post(_hass(), _question("erzähl was"))
    stored = body["sessionAttributes"]["last_answer"]
    assert len(stored) <= 2502
    assert stored.endswith("Wort …")


@pytest.mark.asyncio
async def test_send_contains_question_and_all_parts():
    call = AsyncMock()
    answers = [_result("Erster Teil."), _result("Zweiter Teil."), _result("Dritter Teil.")]
    with patch.object(ak.conversation, "async_converse", AsyncMock(side_effect=answers)):
        _, a = await _post(_hass(call=call), _question("wie geht das"))
        _, b = await _post(_hass(call=call), _question("weiter", a["sessionAttributes"]))
        _, c = await _post(_hass(call=call), _question("mehr", b["sessionAttributes"]))
        await _post(_hass(call=call), _question("schick mir das", c["sessionAttributes"]))
    message = call.call_args.args[2]["message"]
    assert message == "wie geht das\n\nErster Teil. Zweiter Teil. Dritter Teil."


@pytest.mark.asyncio
async def test_new_question_starts_new_message():
    answers = [_result("Alt."), _result("Neu.")]
    with patch.object(ak.conversation, "async_converse", AsyncMock(side_effect=answers)):
        _, a = await _post(_hass(), _question("erste frage"))
        _, b = await _post(_hass(), _question("zweite frage", a["sessionAttributes"]))
    assert b["sessionAttributes"]["last_question"] == "zweite frage"
    assert b["sessionAttributes"]["last_answer"] == "Neu."
