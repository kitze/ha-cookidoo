"""Sensors for Cookidoo Casa (Thermomix TM7)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CookidooCasaCoordinator


@dataclass(frozen=True, kw_only=True)
class CookidooSensorDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _today_recipes(d: dict[str, Any]) -> list[dict[str, Any]]:
    return ((d.get("today") or {}).get("day") or {}).get("recipes") or []


def _recent_recipes(d: dict[str, Any]) -> list[dict[str, Any]]:
    return (d.get("recently_cooked") or {}).get("recipes") or []


def _shopping_summary(d: dict[str, Any]) -> dict[str, Any]:
    return (d.get("shopping") or {}).get("summary") or {}


def _subscription_info(d: dict[str, Any]) -> dict[str, Any]:
    subs = (d.get("profile") or {}).get("subscriptions") or []
    if isinstance(subs, dict):
        subs = subs.get("subscriptions") or subs.get("items") or []
    active = next((s for s in subs if str(s.get("status", "")).upper() == "ACTIVE"), None)
    return active or (subs[0] if subs else {})


SENSORS: tuple[CookidooSensorDescription, ...] = (
    CookidooSensorDescription(
        key="todays_meals",
        name="Today's Meals",
        icon="mdi:silverware-fork-knife",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: len(_today_recipes(d)),
        attrs_fn=lambda d: {
            "date": ((d.get("today") or {}).get("day") or {}).get("date"),
            "titles": [r.get("title") for r in _today_recipes(d) if r.get("title")],
            "meals": [
                {
                    "id": r.get("id"),
                    "title": r.get("title"),
                    "url": r.get("url"),
                    "image": r.get("image") or r.get("imageUrl"),
                    "meal_time": r.get("mealTime"),
                    "recipe_source": r.get("recipeSource"),
                }
                for r in _today_recipes(d)
            ],
        },
    ),
    CookidooSensorDescription(
        key="last_cooked",
        name="Last Cooked",
        icon="mdi:pot-steam-outline",
        value_fn=lambda d: (_recent_recipes(d)[0].get("title") if _recent_recipes(d) else "None"),
        attrs_fn=lambda d: {
            "id": _recent_recipes(d)[0].get("id") if _recent_recipes(d) else None,
            "cooked_at": _recent_recipes(d)[0].get("cookedAt") if _recent_recipes(d) else None,
            "url": _recent_recipes(d)[0].get("url") if _recent_recipes(d) else None,
            "image": _recent_recipes(d)[0].get("image") if _recent_recipes(d) else None,
            "total_history": len(_recent_recipes(d)),
            "recent": [
                {
                    "id": r.get("id"),
                    "title": r.get("title"),
                    "cooked_at": r.get("cookedAt"),
                    "url": r.get("url"),
                }
                for r in _recent_recipes(d)[:15]
            ],
        },
    ),
    CookidooSensorDescription(
        key="shopping_list_count",
        name="Shopping List Remaining",
        icon="mdi:cart-check",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: (
            int(_shopping_summary(d).get("unownedIngredients", 0))
            + int(_shopping_summary(d).get("unownedAdditionalItems", 0))
        ),
        attrs_fn=lambda d: {
            "recipe_count": _shopping_summary(d).get("recipeCount", 0),
            "total_ingredients": _shopping_summary(d).get("totalIngredients", 0),
            "unowned_ingredients": _shopping_summary(d).get("unownedIngredients", 0),
            "additional_items_count": _shopping_summary(d).get("additionalItemsCount", 0),
            "unowned_additional_items": _shopping_summary(d).get("unownedAdditionalItems", 0),
            "recipes": [
                {"id": r.get("recipeId") or r.get("id"), "title": r.get("title")}
                for r in ((d.get("shopping") or {}).get("recipes") or [])
            ],
        },
    ),
    CookidooSensorDescription(
        key="bookmarks",
        name="Bookmarks",
        icon="mdi:bookmark-multiple-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: int((d.get("bookmarks") or {}).get("count", len((d.get("bookmarks") or {}).get("recipes") or []))),
        attrs_fn=lambda d: {
            "recipes": [
                {"id": r.get("id"), "title": r.get("title"), "url": r.get("url")}
                for r in ((d.get("bookmarks") or {}).get("recipes") or [])[:30]
            ],
        },
    ),
    CookidooSensorDescription(
        key="created_recipes",
        name="Created Recipes",
        icon="mdi:chef-hat",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: int((d.get("created") or {}).get("count", len((d.get("created") or {}).get("recipes") or []))),
        attrs_fn=lambda d: {
            "recipes": [
                {
                    "id": r.get("id"),
                    "title": r.get("title"),
                    "devices": r.get("devices"),
                    "url": r.get("url"),
                }
                for r in ((d.get("created") or {}).get("recipes") or [])[:30]
            ],
        },
    ),
    CookidooSensorDescription(
        key="collections",
        name="Collections",
        icon="mdi:folder-heart-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: (
            int((d.get("collections") or {}).get("customCount", 0))
            + int((d.get("collections") or {}).get("managedCount", 0))
        ),
        attrs_fn=lambda d: {
            "custom": [
                {"id": c.get("id"), "title": c.get("title"), "count": c.get("recipeCount")}
                for c in ((d.get("collections") or {}).get("custom") or [])
            ],
            "managed": [
                {"id": c.get("id"), "title": c.get("title"), "count": c.get("recipeCount")}
                for c in ((d.get("collections") or {}).get("managed") or [])
            ],
        },
    ),
    CookidooSensorDescription(
        key="devices",
        name="Thermomix Devices",
        icon="mdi:blender-outline",
        value_fn=lambda d: ", ".join((d.get("devices") or {}).get("thermomixVersions") or []) or "Unknown",
        attrs_fn=lambda d: {
            "thermomix_versions": (d.get("devices") or {}).get("thermomixVersions") or [],
            "accessories": (d.get("devices") or {}).get("accessories") or [],
            "iot_devices": (d.get("devices") or {}).get("iotDevices") or [],
            "handover_capable": bool((d.get("devices") or {}).get("handoverCapable")),
        },
    ),
    CookidooSensorDescription(
        key="subscription",
        name="Subscription",
        icon="mdi:card-account-details-outline",
        value_fn=lambda d: str(_subscription_info(d).get("status") or "unknown").lower(),
        attrs_fn=lambda d: {
            "type": _subscription_info(d).get("type"),
            "expires_at": _subscription_info(d).get("expires") or _subscription_info(d).get("expirationDate"),
            "active": str(_subscription_info(d).get("status") or "").upper() == "ACTIVE",
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: CookidooCasaCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(CookidooCasaSensor(coordinator, entry, desc) for desc in SENSORS)


class CookidooCasaSensor(CoordinatorEntity[CookidooCasaCoordinator], SensorEntity):
    """Sensor representing a Cookidoo Casa domain metric."""

    entity_description: CookidooSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: CookidooCasaCoordinator,
        entry: ConfigEntry,
        description: CookidooSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Thermomix TM7 (Cookidoo)",
            manufacturer="Vorwerk",
            model="Thermomix TM7",
            configuration_url="https://cookidoo.thermomix.com",
        )

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data or {})

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.entity_description.attrs_fn:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data or {})
