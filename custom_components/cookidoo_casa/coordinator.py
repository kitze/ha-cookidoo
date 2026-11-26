"""DataUpdateCoordinator for Cookidoo Casa."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import CookidooCasaAuthError, CookidooCasaClient, CookidooCasaError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class CookidooCasaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls Cookidoo Casa adapter in parallel and feeds all HA platforms."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: CookidooCasaClient,
        scan_interval: int = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=max(30, int(scan_interval))),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        calls = {
            "shopping": self.client.get_shopping_list(),
            "week": self.client.get_meal_plan_week(),
            "today": self.client.get_meal_plan_day("today"),
            "recently_cooked": self.client.get_recently_cooked(),
            "bookmarks": self.client.get_bookmarks(),
            "created": self.client.get_created_recipes(),
            "collections": self.client.get_collections(),
            "devices": self.client.get_devices(),
            "profile": self.client.get_profile(),
        }
        keys = list(calls.keys())
        results = await asyncio.gather(*calls.values(), return_exceptions=True)

        data: dict[str, Any] = dict(self.data or {})
        errors: list[str] = []
        succeeded = 0

        for key, res in zip(keys, results, strict=True):
            if isinstance(res, CookidooCasaAuthError):
                raise ConfigEntryAuthFailed(str(res)) from res
            if isinstance(res, Exception):
                _LOGGER.warning("Cookidoo Casa poll failed for %s: %s", key, res)
                errors.append(f"{key}: {res}")
                continue
            data[key] = res
            succeeded += 1

        if succeeded == 0:
            raise UpdateFailed(f"All Cookidoo Casa endpoints failed: {'; '.join(errors)}")

        data["_partial_errors"] = errors
        return data
