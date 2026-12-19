"""Einrichtung über die Oberfläche: Skill-ID, Agent und Handy."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import CONF_AGENT_ID, CONF_NOTIFY, CONF_SKILL_ID, DOMAIN

SKILL_ID_PREFIX = "amzn1.ask.skill."


def _phones(hass: HomeAssistant) -> list[SelectOptionDict]:
    """Handys aus der HA-App (notify.mobile_app_…)."""
    services = sorted(hass.services.async_services_for_domain("notify"))
    return [
        SelectOptionDict(value=name, label=name.removeprefix("mobile_app_").replace("_", " "))
        for name in services
        if name.startswith("mobile_app_")
    ]


def _schema(hass: HomeAssistant, defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_SKILL_ID, default=defaults.get(CONF_SKILL_ID, "")): TextSelector(),
            vol.Required(CONF_AGENT_ID, default=defaults.get(CONF_AGENT_ID, "")): EntitySelector(
                EntitySelectorConfig(domain="conversation")
            ),
            vol.Optional(
                CONF_NOTIFY, description={"suggested_value": defaults.get(CONF_NOTIFY)}
            ): SelectSelector(
                SelectSelectorConfig(
                    options=_phones(hass), mode=SelectSelectorMode.DROPDOWN, custom_value=True
                )
            ),
        }
    )


def _errors(hass: HomeAssistant, user_input: dict[str, Any]) -> dict[str, str]:
    """Eingaben prüfen; Handy-Feld dabei bereinigen (ohne „notify.“)."""
    errors: dict[str, str] = {}
    if not user_input[CONF_SKILL_ID].strip().startswith(SKILL_ID_PREFIX):
        errors[CONF_SKILL_ID] = "invalid_skill_id"
    phone = (user_input.get(CONF_NOTIFY) or "").strip().removeprefix("notify.")
    if phone:
        user_input[CONF_NOTIFY] = phone
        if not hass.services.has_service("notify", phone):
            errors[CONF_NOTIFY] = "unknown_phone"
    else:
        user_input.pop(CONF_NOTIFY, None)
    return errors


class AlexaKiConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einrichtung."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_SKILL_ID] = user_input[CONF_SKILL_ID].strip()
            errors = _errors(self.hass, user_input)
            if not errors:
                return self.async_create_entry(title="Alexa KI", data=user_input)
        return self.async_show_form(
            step_id="user", data_schema=_schema(self.hass, user_input or {}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AlexaKiOptionsFlow()


class AlexaKiOptionsFlow(OptionsFlow):
    """Skill-ID, Agent oder Handy später ändern."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_SKILL_ID] = user_input[CONF_SKILL_ID].strip()
            errors = _errors(self.hass, user_input)
            if not errors:
                data = {**self.config_entry.data, **user_input}
                if not user_input.get(CONF_NOTIFY):
                    data.pop(CONF_NOTIFY, None)  # Feld geleert: kein Handy mehr
                self.hass.config_entries.async_update_entry(self.config_entry, data=data)
                return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(self.hass, user_input or dict(self.config_entry.data)),
            errors=errors,
        )
