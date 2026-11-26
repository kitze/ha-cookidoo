"""Cookidoo Casa — full Home Assistant integration for Thermomix TM7 & Cookidoo."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CookidooCasaClient, CookidooCasaError
from .const import (
    CONF_BASE_URL,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    PLATFORMS,
    SERVICE_ADD_RECIPE_TO_SHOPPING,
    SERVICE_ADD_TO_COLLECTION,
    SERVICE_BOOKMARK_RECIPE,
    SERVICE_CREATE_COLLECTION,
    SERVICE_CREATE_RECIPE,
    SERVICE_GET_RECIPE,
    SERVICE_IMPORT_URL,
    SERVICE_MOVE_PLANNED_MEAL,
    SERVICE_PLAN_MEAL,
    SERVICE_RATE_RECIPE,
    SERVICE_REMOVE_PLANNED_MEAL,
    SERVICE_REMOVE_RECIPE_FROM_SHOPPING,
    SERVICE_SEARCH_RECIPES,
    SERVICE_SEND_TO_TM7,
    SERVICE_SET_RECIPE_NOTE,
    SERVICE_STOP_TM7_ALERT,
    SERVICE_UNBOOKMARK_RECIPE,
)
from .coordinator import CookidooCasaCoordinator


def _get_coordinator(hass: HomeAssistant) -> CookidooCasaCoordinator:
    entries: dict[str, CookidooCasaCoordinator] = hass.data.get(DOMAIN) or {}
    if not entries:
        raise HomeAssistantError("No Cookidoo Casa integration configured")
    return next(iter(entries.values()))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Cookidoo Casa from a config entry."""
    session = async_get_clientsession(hass)
    client = CookidooCasaClient(
        session=session,
        base_url=entry.data[CONF_BASE_URL],
        token=entry.data[CONF_TOKEN],
    )
    scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    coordinator = CookidooCasaCoordinator(hass, client, scan_interval=scan_interval)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    _register_services(hass)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_PLAN_MEAL):
        return

    async def _run(coro, *, refresh: bool = False) -> dict[str, Any]:
        coord = _get_coordinator(hass)
        try:
            res = await coro(coord)
        except CookidooCasaError as err:
            raise HomeAssistantError(str(err)) from err
        if refresh:
            await coord.async_request_refresh()
        return res

    async def handle_plan_meal(call: ServiceCall) -> None:
        await _run(
            lambda c: c.client.plan_meal(call.data["recipe_id"], call.data.get("date", "today")),
            refresh=True,
        )

    async def handle_remove_planned_meal(call: ServiceCall) -> None:
        await _run(
            lambda c: c.client.remove_planned_meal(call.data["recipe_id"], call.data.get("date", "today")),
            refresh=True,
        )

    async def handle_move_planned_meal(call: ServiceCall) -> None:
        await _run(
            lambda c: c.client.move_planned_meal(
                call.data["recipe_id"], call.data["from_date"], call.data["to_date"]
            ),
            refresh=True,
        )

    async def handle_add_recipe_to_shopping(call: ServiceCall) -> None:
        raw = call.data["recipe_id"]
        ids = raw if isinstance(raw, list) else [raw]
        await _run(lambda c: c.client.add_recipes_to_shopping(ids), refresh=True)

    async def handle_remove_recipe_from_shopping(call: ServiceCall) -> None:
        raw = call.data["id"]
        ids = raw if isinstance(raw, list) else [raw]
        await _run(lambda c: c.client.remove_recipes_from_shopping(ids), refresh=True)

    async def handle_search_recipes(call: ServiceCall) -> ServiceResponse:
        return await _run(
            lambda c: c.client.search_recipes(
                query=call.data["query"],
                languages=call.data.get("languages"),
                tmv=call.data.get("tmv"),
                difficulty=call.data.get("difficulty"),
                ingredients=call.data.get("ingredients"),
                exclude_ingredients=call.data.get("exclude_ingredients"),
                sortby=call.data.get("sortby"),
                limit=call.data.get("limit", 10),
            )
        )

    async def handle_get_recipe(call: ServiceCall) -> ServiceResponse:
        return await _run(
            lambda c: c.client.get_recipe(
                recipe_id=call.data.get("recipe_id"),
                url=call.data.get("url"),
            )
        )

    async def handle_bookmark(call: ServiceCall) -> None:
        await _run(lambda c: c.client.bookmark_recipe(call.data["recipe_id"]), refresh=True)

    async def handle_unbookmark(call: ServiceCall) -> None:
        await _run(lambda c: c.client.unbookmark_recipe(call.data["recipe_id"]), refresh=True)

    async def handle_create_collection(call: ServiceCall) -> ServiceResponse:
        return await _run(lambda c: c.client.create_collection(call.data["title"]), refresh=True)

    async def handle_add_to_collection(call: ServiceCall) -> None:
        await _run(
            lambda c: c.client.add_to_collection(call.data["collection_id"], call.data["recipe_id"]),
            refresh=True,
        )

    async def handle_set_note(call: ServiceCall) -> None:
        await _run(lambda c: c.client.set_recipe_note(call.data["recipe_id"], call.data["text"]))

    async def handle_rate(call: ServiceCall) -> None:
        await _run(lambda c: c.client.rate_recipe(call.data["recipe_id"], int(call.data["rating"])))

    async def handle_import_url(call: ServiceCall) -> ServiceResponse:
        return await _run(lambda c: c.client.import_url(call.data["recipe_url"]), refresh=True)

    async def handle_create_recipe(call: ServiceCall) -> ServiceResponse:
        payload: dict[str, Any] = {
            "title": call.data["title"],
            "devices": call.data.get("devices") or ["TM7"],
        }
        for src, dst in (
            ("ingredients", "ingredients"),
            ("steps", "steps"),
            ("tips", "tips"),
            ("prep_time_minutes", "prepTimeMinutes"),
            ("total_time_minutes", "totalTimeMinutes"),
            ("servings", "servings"),
            ("hero_image_url", "heroImageUrl"),
            ("skip_image", "skipImage"),
        ):
            if src in call.data and call.data[src] is not None:
                payload[dst] = call.data[src]
        return await _run(lambda c: c.client.create_recipe(payload), refresh=True)

    async def handle_send_to_tm7(call: ServiceCall) -> ServiceResponse:
        return await _run(
            lambda c: c.client.send_to_tm7(call.data["recipe_id"], call.data.get("device_id"))
        )

    async def handle_stop_tm7_alert(call: ServiceCall) -> ServiceResponse:
        return await _run(lambda c: c.client.stop_tm7_alert(call.data.get("device_id")))

    hass.services.async_register(
        DOMAIN,
        SERVICE_PLAN_MEAL,
        handle_plan_meal,
        schema=vol.Schema({vol.Required("recipe_id"): cv.string, vol.Optional("date", default="today"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REMOVE_PLANNED_MEAL,
        handle_remove_planned_meal,
        schema=vol.Schema({vol.Required("recipe_id"): cv.string, vol.Optional("date", default="today"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_MOVE_PLANNED_MEAL,
        handle_move_planned_meal,
        schema=vol.Schema(
            {
                vol.Required("recipe_id"): cv.string,
                vol.Required("from_date"): cv.string,
                vol.Required("to_date"): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_RECIPE_TO_SHOPPING,
        handle_add_recipe_to_shopping,
        schema=vol.Schema({vol.Required("recipe_id"): vol.Any(cv.string, [cv.string])}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REMOVE_RECIPE_FROM_SHOPPING,
        handle_remove_recipe_from_shopping,
        schema=vol.Schema({vol.Required("id"): vol.Any(cv.string, [cv.string])}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEARCH_RECIPES,
        handle_search_recipes,
        schema=vol.Schema(
            {
                vol.Required("query"): cv.string,
                vol.Optional("languages"): cv.string,
                vol.Optional("tmv"): cv.string,
                vol.Optional("difficulty"): cv.string,
                vol.Optional("ingredients"): cv.string,
                vol.Optional("exclude_ingredients"): cv.string,
                vol.Optional("sortby"): cv.string,
                vol.Optional("limit", default=10): vol.All(int, vol.Range(min=1, max=50)),
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_RECIPE,
        handle_get_recipe,
        schema=vol.Schema({vol.Optional("recipe_id"): cv.string, vol.Optional("url"): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_BOOKMARK_RECIPE,
        handle_bookmark,
        schema=vol.Schema({vol.Required("recipe_id"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UNBOOKMARK_RECIPE,
        handle_unbookmark,
        schema=vol.Schema({vol.Required("recipe_id"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CREATE_COLLECTION,
        handle_create_collection,
        schema=vol.Schema({vol.Required("title"): cv.string}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_TO_COLLECTION,
        handle_add_to_collection,
        schema=vol.Schema({vol.Required("collection_id"): cv.string, vol.Required("recipe_id"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_RECIPE_NOTE,
        handle_set_note,
        schema=vol.Schema({vol.Required("recipe_id"): cv.string, vol.Required("text"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RATE_RECIPE,
        handle_rate,
        schema=vol.Schema({vol.Required("recipe_id"): cv.string, vol.Required("rating"): vol.All(int, vol.Range(min=1, max=5))}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_IMPORT_URL,
        handle_import_url,
        schema=vol.Schema({vol.Required("recipe_url"): cv.string}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CREATE_RECIPE,
        handle_create_recipe,
        schema=vol.Schema(
            {
                vol.Required("title"): cv.string,
                vol.Optional("ingredients"): [cv.string],
                vol.Optional("steps"): list,
                vol.Optional("tips"): cv.string,
                vol.Optional("devices"): [cv.string],
                vol.Optional("prep_time_minutes"): vol.Coerce(int),
                vol.Optional("total_time_minutes"): vol.Coerce(int),
                vol.Optional("servings"): dict,
                vol.Optional("hero_image_url"): cv.string,
                vol.Optional("skip_image"): cv.boolean,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_TO_TM7,
        handle_send_to_tm7,
        schema=vol.Schema({vol.Required("recipe_id"): cv.string, vol.Optional("device_id"): cv.string}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_STOP_TM7_ALERT,
        handle_stop_tm7_alert,
        schema=vol.Schema({vol.Optional("device_id"): cv.string}),
        supports_response=SupportsResponse.OPTIONAL,
    )
