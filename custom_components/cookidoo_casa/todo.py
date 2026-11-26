"""Native 2-way Home Assistant To-Do lists for Cookidoo Shopping List & Additional Purchases."""

from __future__ import annotations

from typing import Any

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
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
            CookidooShoppingIngredientsTodo(coordinator, entry),
            CookidooAdditionalPurchasesTodo(coordinator, entry),
        ]
    )


class CookidooShoppingIngredientsTodo(CoordinatorEntity[CookidooCasaCoordinator], TodoListEntity):
    """2-way sync of Cookidoo recipe shopping-list ingredients (check/uncheck + add custom item)."""

    _attr_has_entity_name = True
    _attr_name = "Shopping List"
    _attr_icon = "mdi:cart-outline"
    _attr_supported_features = (
        TodoListEntityFeature.UPDATE_TODO_ITEM | TodoListEntityFeature.CREATE_TODO_ITEM
    )

    def __init__(self, coordinator: CookidooCasaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_shopping_list"
        self._attr_device_info = _device_info(entry)

    @property
    def todo_items(self) -> list[TodoItem]:
        shopping = (self.coordinator.data or {}).get("shopping") or {}
        items: list[TodoItem] = []
        for recipe in shopping.get("recipes") or []:
            r_title = recipe.get("title") or ""
            for ing in recipe.get("ingredients") or []:
                uid = str(ing.get("id") or "")
                if not uid:
                    continue
                summary = (ing.get("text") or ing.get("name") or "").strip()
                if not summary:
                    continue
                status = (
                    TodoItemStatus.COMPLETED
                    if ing.get("isOwned")
                    else TodoItemStatus.NEEDS_ACTION
                )
                desc_parts = [p for p in [r_title, ing.get("category")] if p]
                items.append(
                    TodoItem(
                        uid=f"ing:{uid}",
                        summary=summary,
                        status=status,
                        description=" · ".join(desc_parts) if desc_parts else None,
                    )
                )
        return items

    async def async_create_todo_item(self, item: TodoItem) -> None:
        if item.summary:
            await self.coordinator.client.add_shopping_items([item.summary])
            await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        uid = str(item.uid or "")
        if uid.startswith("ing:"):
            ing_id = uid[4:]
            is_owned = item.status == TodoItemStatus.COMPLETED
            await self.coordinator.client.set_shopping_owned(
                ingredients=[{"id": ing_id, "isOwned": is_owned}]
            )
            await self.coordinator.async_request_refresh()


class CookidooAdditionalPurchasesTodo(CoordinatorEntity[CookidooCasaCoordinator], TodoListEntity):
    """2-way sync of Cookidoo additional purchases (create, rename, check/uncheck, delete)."""

    _attr_has_entity_name = True
    _attr_name = "Additional Purchases"
    _attr_icon = "mdi:basket-plus-outline"
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
    )

    def __init__(self, coordinator: CookidooCasaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_additional_purchases"
        self._attr_device_info = _device_info(entry)

    @property
    def todo_items(self) -> list[TodoItem]:
        shopping = (self.coordinator.data or {}).get("shopping") or {}
        items: list[TodoItem] = []
        for entry in shopping.get("additionalItems") or []:
            uid = str(entry.get("id") or "")
            name = (entry.get("name") or "").strip()
            if not uid or not name:
                continue
            status = (
                TodoItemStatus.COMPLETED
                if entry.get("isOwned")
                else TodoItemStatus.NEEDS_ACTION
            )
            items.append(TodoItem(uid=uid, summary=name, status=status))
        return items

    async def async_create_todo_item(self, item: TodoItem) -> None:
        if item.summary:
            await self.coordinator.client.add_shopping_items([item.summary])
            await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        uid = str(item.uid or "")
        if not uid:
            return
        existing = {str(x.get("id")): x for x in ((self.coordinator.data or {}).get("shopping") or {}).get("additionalItems") or []}
        prev = existing.get(uid) or {}
        if item.summary and item.summary != prev.get("name"):
            await self.coordinator.client.edit_shopping_items([{"id": uid, "name": item.summary}])
        if item.status is not None:
            is_owned = item.status == TodoItemStatus.COMPLETED
            if bool(prev.get("isOwned")) != is_owned:
                await self.coordinator.client.set_shopping_owned(
                    additional_items=[{"id": uid, "isOwned": is_owned}]
                )
        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        if uids:
            await self.coordinator.client.remove_shopping_items(list(uids))
            await self.coordinator.async_request_refresh()
