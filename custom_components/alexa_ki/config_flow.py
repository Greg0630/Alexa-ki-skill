"""Einrichtung über die Oberfläche: Skill-ID und Agent."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig, TextSelector

from .const import CONF_AGENT_ID, CONF_SKILL_ID, DOMAIN

SKILL_ID_PREFIX = "amzn1.ask.skill."


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_SKILL_ID, default=defaults.get(CONF_SKILL_ID, "")): TextSelector(),
            vol.Required(CONF_AGENT_ID, default=defaults.get(CONF_AGENT_ID, "")): EntitySelector(
                EntitySelectorConfig(domain="conversation")
            ),
        }
    )


def _errors(user_input: dict[str, Any]) -> dict[str, str]:
    if not user_input[CONF_SKILL_ID].strip().startswith(SKILL_ID_PREFIX):
        return {CONF_SKILL_ID: "invalid_skill_id"}
    return {}


class AlexaKiConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einrichtung."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_SKILL_ID] = user_input[CONF_SKILL_ID].strip()
            errors = _errors(user_input)
            if not errors:
                return self.async_create_entry(title="Alexa KI", data=user_input)
        return self.async_show_form(
            step_id="user", data_schema=_schema(user_input or {}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AlexaKiOptionsFlow()


class AlexaKiOptionsFlow(OptionsFlow):
    """Skill-ID oder Agent später ändern."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_SKILL_ID] = user_input[CONF_SKILL_ID].strip()
            errors = _errors(user_input)
            if not errors:
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data={**self.config_entry.data, **user_input}
                )
                return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(user_input or dict(self.config_entry.data)),
            errors=errors,
        )
