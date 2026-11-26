"""Buttons for Cookidoo Casa."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CookidooCasaCoordinator


def _device_info(entry: ConfigEntry) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name="Thermomix TM7 (Cookidoo)",
        manufacturer="Vorwerk",
        model="Thermomix TM7",
        configuration_url="https://cookidoo.thermomix.com",
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: CookidooCasaCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            CookidooRefreshButton(coordinator, entry),
            CookidooClearShoppingButton(coordinator, entry),
        ]
    )


class CookidooRefreshButton(CoordinatorEntity[CookidooCasaCoordinator], ButtonEntity):
    """Force an immediate refresh of all Cookidoo data."""

    _attr_has_entity_name = True
    _attr_name = "Refresh Now"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator: CookidooCasaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_refresh"
        self._attr_device_info = _device_info(entry)

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()


class CookidooClearShoppingButton(CoordinatorEntity[CookidooCasaCoordinator], ButtonEntity):
    """Clear the Cookidoo shopping list."""

    _attr_has_entity_name = True
    _attr_name = "Clear Shopping List"
    _attr_icon = "mdi:cart-remove"

    def __init__(self, coordinator: CookidooCasaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_clear_shopping"
        self._attr_device_info = _device_info(entry)

    async def async_press(self) -> None:
        await self.coordinator.client.clear_shopping_list()
        await self.coordinator.async_request_refresh()
