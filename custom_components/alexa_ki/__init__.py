"""Alexa KI: Fragen von einem Alexa-Skill an einen Home-Assistant-Agenten weitergeben."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
import time
from typing import Any

from aiohttp import ClientError, ClientTimeout, web
import certifi
from cryptography import x509

from homeassistant.components import conversation
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.http import KEY_HASS
from homeassistant.helpers.intent import IntentResponseType

from . import speech, verify
from .const import (
    API_PATH,
    CERT_FETCH_TIMEOUT,
    CONF_AGENT_ID,
    CONF_NOTIFY,
    CONF_SKILL_ID,
    CONTINUE_QUESTION,
    DOMAIN,
    INTENT_QUESTION,
    LANGUAGE,
    MAX_CHARS_DETAIL,
    MAX_CHARS_SHORT,
    MAX_CHARS_STORED,
    MIN_AGENT_TIME,
    NOTIFY_TIMEOUT,
    NOTIFY_TITLE,
    REQUEST_BUDGET,
    SLOT_QUESTION,
    TEXT_BYE,
    TEXT_ERROR,
    TEXT_HELP,
    TEXT_LAUNCH,
    TEXT_NO_PHONE,
    TEXT_NOT_UNDERSTOOD,
    TEXT_NOTHING_TO_SEND,
    TEXT_SEND_FAILED,
    TEXT_SENT,
)

_LOGGER = logging.getLogger(__name__)

END_INTENTS = {
    "AMAZON.StopIntent",
    "AMAZON.CancelIntent",
    "AMAZON.NoIntent",
    "AMAZON.NavigateHomeIntent",
}


def _load_roots() -> list[x509.Certificate]:
    with open(certifi.where(), "rb") as file:
        return verify.load_roots(file.read())


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Endpunkt einrichten."""
    data = hass.data.setdefault(DOMAIN, {})
    if "roots" not in data:
        data["roots"] = await hass.async_add_executor_job(_load_roots)
        data["certs"] = {}
    if not data.get("view_registered"):
        # Views lassen sich nicht wieder abmelden: nur einmal registrieren.
        hass.http.register_view(AlexaKiView())
        data["view_registered"] = True
    data["entry"] = entry
    entry.async_on_unload(entry.add_update_listener(_async_update))
    return True


async def _async_update(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Endpunkt abschalten (die URL antwortet dann mit 503)."""
    hass.data.get(DOMAIN, {}).pop("entry", None)
    return True


def _reply(text: str | None, end: bool, attributes: dict[str, Any] | None = None) -> web.Response:
    response: dict[str, Any] = {"shouldEndSession": end}
    if text:
        response["outputSpeech"] = {"type": "PlainText", "text": text}
    return web.json_response(
        {"version": "1.0", "sessionAttributes": attributes or {}, "response": response}
    )


def _forget_answer(attrs: dict[str, Any]) -> dict[str, Any]:
    """Nach einem Fehler: „weiter“ und „schick mir das“ nicht mit der alten Antwort."""
    for key in ("rest", "last_question", "last_answer"):
        attrs.pop(key, None)
    return attrs


class AlexaKiView(HomeAssistantView):
    """Nimmt Anfragen von Alexa entgegen. Echtheit wird über Amazons Signatur geprüft."""

    url = API_PATH
    name = "api:alexa_ki"
    requires_auth = False

    async def post(self, request: web.Request) -> web.Response:
        hass = request.app[KEY_HASS]
        data = hass.data.get(DOMAIN, {})
        entry: ConfigEntry | None = data.get("entry")
        if entry is None:
            return web.Response(status=503)

        # Ein Zeitbudget für alles: Alexa wartet nur ca. 8 Sekunden.
        deadline = time.monotonic() + REQUEST_BUDGET
        body = await request.read()
        _LOGGER.debug(
            "Anfrage: %d Bytes, Zertifikat-URL %s, Signatur %s",
            len(body),
            request.headers.get("SignatureCertChainUrl", "-"),
            "ja" if request.headers.get("Signature-256") else "nein",
        )
        try:
            payload = json.loads(body)
            await self._verify(hass, data, request, body, payload, entry.data[CONF_SKILL_ID])
        except (verify.VerificationError, ValueError, TypeError, AttributeError) as err:
            _LOGGER.debug("Anfrage abgelehnt: %s", err)
            return web.Response(status=400)

        try:
            response = await self._handle(hass, entry, payload, deadline)
            _LOGGER.debug("Antwort gesendet: %s", response.text)
            return response
        except Exception:  # noqa: BLE001 - Alexa soll immer eine Ansage bekommen
            _LOGGER.exception("Fehler bei der Verarbeitung")
            attrs = verify.get_path(payload, "session", "attributes")
            return _reply(TEXT_ERROR, False, attrs if isinstance(attrs, dict) else None)

    async def _verify(
        self,
        hass: HomeAssistant,
        data: dict[str, Any],
        request: web.Request,
        body: bytes,
        payload: dict[str, Any],
        skill_id: str,
    ) -> None:
        now = datetime.now(timezone.utc)
        verify.check_request(payload, skill_id, now)

        url = request.headers.get("SignatureCertChainUrl", "")
        signature = request.headers.get("Signature-256", "")
        if not url or not signature:
            raise verify.VerificationError("Signatur-Header fehlen")
        verify.check_cert_url(url)

        cache: dict[str, bytes] = data["certs"]
        if url not in cache:
            session = async_get_clientsession(hass)
            try:
                async with session.get(url, timeout=ClientTimeout(total=CERT_FETCH_TIMEOUT)) as resp:
                    resp.raise_for_status()
                    cache[url] = await resp.read()
            except (ClientError, TimeoutError) as err:
                raise verify.VerificationError(f"Zertifikat nicht ladbar: {err}") from err
        try:
            key = verify.load_signing_key(cache[url], data["roots"], now)
        except verify.VerificationError:
            cache.pop(url, None)
            raise
        verify.check_signature(key, signature, body)

    async def _handle(
        self, hass: HomeAssistant, entry: ConfigEntry, payload: dict[str, Any], deadline: float
    ) -> web.Response:
        req = payload.get("request") or {}
        attrs: dict[str, Any] = dict((payload.get("session") or {}).get("attributes") or {})
        kind = req.get("type")

        if kind == "LaunchRequest":
            return _reply(TEXT_LAUNCH, False)
        if kind == "SessionEndedRequest":
            return _reply(None, True)
        if kind != "IntentRequest":
            return _reply(None, True)

        intent = req.get("intent") or {}
        name = intent.get("name")
        if name in END_INTENTS:
            return _reply(TEXT_BYE, True)
        if name == "AMAZON.HelpIntent":
            return _reply(TEXT_HELP, False, attrs)
        if name != INTENT_QUESTION:
            return _reply(TEXT_NOT_UNDERSTOOD, False, attrs)

        question = (((intent.get("slots") or {}).get(SLOT_QUESTION) or {}).get("value") or "").strip()
        if not question:
            return _reply(TEXT_NOT_UNDERSTOOD, False, attrs)
        if speech.is_goodbye(question):
            return _reply(TEXT_BYE, True)
        if speech.is_send(question):
            return _reply(await self._send(hass, entry, attrs), False, attrs)
        if speech.is_continue(question) and attrs.get("rest"):
            # Rest der letzten Antwort vorlesen, ohne die KI zu fragen.
            text, attrs["rest"] = speech.take(attrs["rest"], MAX_CHARS_DETAIL)
            return _reply(text, False, attrs)

        # „weiter“ ohne Rest: die KI soll das Thema fortsetzen.
        prompt = CONTINUE_QUESTION if speech.is_continue(question) else question
        started = time.monotonic()
        timeout = max(MIN_AGENT_TIME, deadline - started)
        try:
            result = await asyncio.wait_for(
                conversation.async_converse(
                    hass,
                    prompt,
                    attrs.get("conversation_id"),
                    Context(),
                    language=LANGUAGE,
                    agent_id=entry.data[CONF_AGENT_ID],
                ),
                timeout,
            )
        except TimeoutError:
            _LOGGER.warning("KI zu langsam (> %.1f s): %s", timeout, prompt)
            return _reply(TEXT_ERROR, False, _forget_answer(attrs))
        elapsed = time.monotonic() - started

        answer = result.response.speech.get("plain", {}).get("speech", "")
        if result.response.response_type == IntentResponseType.ERROR or not answer:
            _LOGGER.warning("KI-Fehler: %s", answer)
            return _reply(TEXT_ERROR, False, _forget_answer(attrs))

        full = speech.shorten(speech.clean(answer), MAX_CHARS_STORED)
        limit = MAX_CHARS_DETAIL if speech.wants_detail(question) else MAX_CHARS_SHORT
        text, attrs["rest"] = speech.take(full, limit)
        if prompt == CONTINUE_QUESTION and attrs.get("last_answer"):
            # Fortsetzung gehört zur selben Frage: für „schick mir das“ anhängen.
            combined = f"{attrs['last_answer']} {full}"
            attrs["last_answer"] = speech.shorten(combined, MAX_CHARS_STORED)
        else:
            attrs["last_question"] = question
            attrs["last_answer"] = full
        _LOGGER.debug("Antwort nach %.1f s, %d Zeichen", elapsed, len(text))
        if result.conversation_id:
            attrs["conversation_id"] = result.conversation_id
        return _reply(text, False, attrs)

    async def _send(self, hass: HomeAssistant, entry: ConfigEntry, attrs: dict[str, Any]) -> str:
        """Letzte Frage und ungekürzte Antwort ans Handy schicken."""
        service = entry.data.get(CONF_NOTIFY)
        if not service:
            return TEXT_NO_PHONE
        answer = attrs.get("last_answer")
        if not answer:
            return TEXT_NOTHING_TO_SEND
        message = f"{attrs.get('last_question', '')}\n\n{answer}".strip()
        try:
            await asyncio.wait_for(
                hass.services.async_call(
                    "notify",
                    service,
                    {"title": NOTIFY_TITLE, "message": message},
                    blocking=True,
                ),
                NOTIFY_TIMEOUT,
            )
        except (HomeAssistantError, TimeoutError) as err:
            _LOGGER.warning("Schicken an notify.%s fehlgeschlagen: %s", service, err)
            return TEXT_SEND_FAILED
        return TEXT_SENT
