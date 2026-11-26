"""Config flow for Cookidoo Casa."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CookidooCasaAuthError, CookidooCasaClient, CookidooCasaError
from .const import (
    CONF_BASE_URL,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    DEFAULT_BASE_URL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)


class CookidooCasaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Cookidoo Casa."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            base_url = str(user_input[CONF_BASE_URL]).strip().rstrip("/")
            token = str(user_input[CONF_TOKEN]).strip()
            scan_interval = int(user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))

            session = async_get_clientsession(self.hass)
            client = CookidooCasaClient(session, base_url, token)
            try:
                await client.health()
                profile = await client.get_profile()
            except CookidooCasaAuthError:
                errors["base"] = "invalid_auth"
            except CookidooCasaError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(base_url.lower())
                self._abort_if_unique_id_configured()
                user = profile.get("user") or {}
                label = user.get("username") or user.get("email") or "Cookidoo"
                return self.async_create_entry(
                    title=f"Cookidoo ({label})",
                    data={
                        CONF_BASE_URL: base_url,
                        CONF_TOKEN: token,
                    },
                    options={CONF_SCAN_INTERVAL: scan_interval},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_BASE_URL, default=DEFAULT_BASE_URL): str,
                vol.Required(CONF_TOKEN): str,
                vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
                    int, vol.Range(min=30, max=3600)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return CookidooCasaOptionsFlow(config_entry)


class CookidooCasaOptionsFlow(OptionsFlow):
    """Options flow for Cookidoo Casa."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = self._config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                    int, vol.Range(min=30, max=3600)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
