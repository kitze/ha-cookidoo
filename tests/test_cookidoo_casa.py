"""Unit tests for Cookidoo Casa Home Assistant custom component."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from pathlib import Path
import sys
import types
from unittest.mock import AsyncMock

import pytest

# Lightweight stubs for homeassistant modules so tests run without full HA runtime.
def _install_ha_stubs() -> None:
    if "homeassistant" in sys.modules:
        return
    ha = types.ModuleType("homeassistant")
    sys.modules["homeassistant"] = ha

    for mod_name in [
        "homeassistant.core",
        "homeassistant.exceptions",
        "homeassistant.config_entries",
        "homeassistant.helpers",
        "homeassistant.helpers.aiohttp_client",
        "homeassistant.helpers.config_validation",
        "homeassistant.helpers.device_registry",
        "homeassistant.helpers.entity_platform",
        "homeassistant.helpers.update_coordinator",
        "homeassistant.components",
        "homeassistant.components.todo",
        "homeassistant.components.calendar",
        "homeassistant.components.sensor",
        "homeassistant.components.button",
    ]:
        sys.modules[mod_name] = types.ModuleType(mod_name)

    class _Base:
        def __init__(self, *args, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    class _CoordinatorEntity:
        def __class_getitem__(cls, _item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

    class _DataUpdateCoordinator:
        def __class_getitem__(cls, _item):
            return cls

        def __init__(self, hass, logger, *, name, update_interval):
            self.hass = hass
            self.name = name
            self.update_interval = update_interval
            self.data = None

    class _TodoItem:
        def __init__(self, uid=None, summary=None, status=None, description=None):
            self.uid = uid
            self.summary = summary
            self.status = status
            self.description = description

    class _TodoItemStatus:
        NEEDS_ACTION = "needs_action"
        COMPLETED = "completed"

    class _TodoListEntityFeature:
        CREATE_TODO_ITEM = 1
        DELETE_TODO_ITEM = 2
        UPDATE_TODO_ITEM = 4

    class _CalendarEntityFeature:
        DELETE_EVENT = 2

    class _CalendarEvent:
        def __init__(self, start, end, summary, description=None, uid=None):
            self.start = start
            self.end = end
            self.summary = summary
            self.description = description
            self.uid = uid

    class _SensorStateClass:
        MEASUREMENT = "measurement"

    from dataclasses import dataclass

    @dataclass(frozen=True, kw_only=True)
    class _SensorEntityDescription:
        key: str
        name: str | None = None
        icon: str | None = None
        state_class: str | None = None

    sys.modules["homeassistant.core"].HomeAssistant = object
    sys.modules["homeassistant.core"].ServiceCall = object
    sys.modules["homeassistant.core"].ServiceResponse = dict
    sys.modules["homeassistant.core"].SupportsResponse = types.SimpleNamespace(ONLY="only", OPTIONAL="optional")
    sys.modules["homeassistant.core"].callback = lambda fn: fn
    sys.modules["homeassistant.exceptions"].ConfigEntryAuthFailed = RuntimeError
    sys.modules["homeassistant.exceptions"].HomeAssistantError = RuntimeError
    sys.modules["homeassistant.config_entries"].ConfigEntry = _Base
    sys.modules["homeassistant.config_entries"].ConfigFlow = _Base
    sys.modules["homeassistant.config_entries"].ConfigFlowResult = dict
    sys.modules["homeassistant.config_entries"].OptionsFlow = _Base
    sys.modules["homeassistant.helpers.aiohttp_client"].async_get_clientsession = lambda hass: None
    sys.modules["homeassistant.helpers.config_validation"].string = str
    sys.modules["homeassistant.helpers.device_registry"].DeviceInfo = dict
    sys.modules["homeassistant.helpers.entity_platform"].AddEntitiesCallback = object
    sys.modules["homeassistant.helpers.update_coordinator"].CoordinatorEntity = _CoordinatorEntity
    sys.modules["homeassistant.helpers.update_coordinator"].DataUpdateCoordinator = _DataUpdateCoordinator
    sys.modules["homeassistant.helpers.update_coordinator"].UpdateFailed = RuntimeError
    sys.modules["homeassistant.components.todo"].TodoItem = _TodoItem
    sys.modules["homeassistant.components.todo"].TodoItemStatus = _TodoItemStatus
    sys.modules["homeassistant.components.todo"].TodoListEntity = _Base
    sys.modules["homeassistant.components.todo"].TodoListEntityFeature = _TodoListEntityFeature
    sys.modules["homeassistant.components.calendar"].CalendarEntity = _Base
    sys.modules["homeassistant.components.calendar"].CalendarEntityFeature = _CalendarEntityFeature
    sys.modules["homeassistant.components.calendar"].CalendarEvent = _CalendarEvent
    sys.modules["homeassistant.components.sensor"].SensorEntity = _Base
    sys.modules["homeassistant.components.sensor"].SensorEntityDescription = _SensorEntityDescription
    sys.modules["homeassistant.components.sensor"].SensorStateClass = _SensorStateClass
    sys.modules["homeassistant.components.button"].ButtonEntity = _Base


_install_ha_stubs()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.cookidoo_casa.calendar import CookidooMealPlanCalendar, _parse_day_events  # noqa: E402
from custom_components.cookidoo_casa.sensor import SENSORS, CookidooCasaSensor  # noqa: E402
from custom_components.cookidoo_casa.todo import (  # noqa: E402
    CookidooAdditionalPurchasesTodo,
    CookidooShoppingIngredientsTodo,
)
from homeassistant.components.todo import TodoItem, TodoItemStatus  # noqa: E402


SAMPLE_DATA = {
    "today": {
        "day": {
            "date": date.today().isoformat(),
            "recipes": [
                {"id": "r913453", "title": "Pumpkin Soup", "url": "https://cookidoo.thermomix.com/recipes/recipe/en-US/r913453", "mealTime": "DINNER"}
            ],
        }
    },
    "week": {
        "days": [
            {
                "date": date.today().isoformat(),
                "recipes": [
                    {"id": "r913453", "title": "Pumpkin Soup", "url": "https://cookidoo.thermomix.com/recipes/recipe/en-US/r913453", "mealTime": "DINNER"}
                ],
            }
        ]
    },
    "shopping": {
        "summary": {
            "recipeCount": 1,
            "totalIngredients": 2,
            "unownedIngredients": 1,
            "additionalItemsCount": 1,
            "unownedAdditionalItems": 1,
        },
        "recipes": [
            {
                "id": "u1",
                "recipeId": "r913453",
                "title": "Pumpkin Soup",
                "ingredients": [
                    {"id": "i1", "text": "500 g pumpkin", "isOwned": False, "category": "Vegetables"},
                    {"id": "i2", "text": "1 tsp salt", "isOwned": True, "category": "Spices"},
                ],
            }
        ],
        "additionalItems": [
            {"id": "a1", "name": "Oat milk", "isOwned": False},
        ],
    },
    "recently_cooked": {
        "recipes": [{"id": "r100", "title": "Carbonara", "cookedAt": "2026-11-25T18:00:00Z", "url": "https://cookidoo.thermomix.com/recipes/recipe/en-US/r100"}]
    },
    "bookmarks": {"count": 40, "recipes": [{"id": "r100", "title": "Carbonara"}]},
    "created": {"count": 3, "recipes": [{"id": "01ABC", "title": "Banana Bread", "devices": ["TM7"]}]},
    "collections": {"customCount": 2, "managedCount": 3, "custom": [], "managed": []},
    "devices": {"thermomixVersions": ["TM7"], "accessories": [], "iotDevices": [], "handoverCapable": False},
    "profile": {"subscriptions": [{"status": "ACTIVE", "type": "REGULAR", "expires": "2027-01-01"}]},
}


class FakeCoordinator:
    def __init__(self, data):
        self.data = data
        self.client = AsyncMock()
        self.async_request_refresh = AsyncMock()


def test_sensors_extract_values_and_attributes():
    coord = FakeCoordinator(SAMPLE_DATA)
    entry = types.SimpleNamespace(entry_id="test_entry")
    values = {}
    for desc in SENSORS:
        entity = CookidooCasaSensor(coord, entry, desc)
        values[desc.key] = (entity.native_value, entity.extra_state_attributes)

    assert values["todays_meals"][0] == 1
    assert values["todays_meals"][1]["titles"] == ["Pumpkin Soup"]
    assert values["last_cooked"][0] == "Carbonara"
    assert values["shopping_list_count"][0] == 2
    assert values["bookmarks"][0] == 40
    assert values["created_recipes"][0] == 3
    assert values["collections"][0] == 5
    assert values["devices"][0] == "TM7"
    assert values["subscription"][0] == "active"


def test_todo_lists_two_way_sync():
    coord = FakeCoordinator(SAMPLE_DATA)
    entry = types.SimpleNamespace(entry_id="test_entry")

    shop = CookidooShoppingIngredientsTodo(coord, entry)
    assert len(shop.todo_items) == 2
    assert shop.todo_items[0].status == TodoItemStatus.NEEDS_ACTION
    assert shop.todo_items[1].status == TodoItemStatus.COMPLETED

    asyncio.run(shop.async_update_todo_item(TodoItem(uid="ing:i1", summary="500 g pumpkin", status=TodoItemStatus.COMPLETED)))
    coord.client.set_shopping_owned.assert_awaited_once_with(ingredients=[{"id": "i1", "isOwned": True}])

    extra = CookidooAdditionalPurchasesTodo(coord, entry)
    assert len(extra.todo_items) == 1
    assert extra.todo_items[0].summary == "Oat milk"

    asyncio.run(extra.async_create_todo_item(TodoItem(summary="Lemons")))
    coord.client.add_shopping_items.assert_awaited_once_with(["Lemons"])

    asyncio.run(extra.async_delete_todo_items(["a1"]))
    coord.client.remove_shopping_items.assert_awaited_once_with(["a1"])


def test_calendar_events_and_delete():
    coord = FakeCoordinator(SAMPLE_DATA)
    coord.client.get_meal_plan_week.return_value = SAMPLE_DATA["week"]
    entry = types.SimpleNamespace(entry_id="test_entry")

    cal = CookidooMealPlanCalendar(coord, entry)
    assert cal.event is not None
    assert "Pumpkin Soup" in cal.event.summary

    now = datetime.now()
    events = asyncio.run(cal.async_get_events(None, now - timedelta(days=1), now + timedelta(days=3)))
    assert len(events) == 1
    assert events[0].uid == f"{date.today().isoformat()}:r913453"

    asyncio.run(cal.async_delete_event(events[0].uid))
    coord.client.remove_planned_meal.assert_awaited_once_with("r913453", date=date.today().isoformat())
