"""Native Home Assistant Calendar entity for Cookidoo My Week meal planner."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEntityFeature, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CookidooCasaCoordinator


def _parse_day_events(days: list[dict[str, Any]]) -> list[CalendarEvent]:
    events: list[CalendarEvent] = []
    for day in days:
        raw_date = day.get("date")
        if not raw_date:
            continue
        try:
            d = date.fromisoformat(str(raw_date)[:10])
        except ValueError:
            continue
        for rec in day.get("recipes") or []:
            rid = str(rec.get("id") or "")
            title = str(rec.get("title") or rid or "Cookidoo Recipe")
            meal_time = rec.get("mealTime")
            summary = f"[{meal_time.title()}] {title}" if meal_time and meal_time != "NONE" else title
            desc_lines = [f"Recipe ID: {rid}"]
            if rec.get("url"):
                desc_lines.append(str(rec["url"]))
            if rec.get("totalTimeMinutes"):
                desc_lines.append(f"Total time: {rec['totalTimeMinutes']} min")
            events.append(
                CalendarEvent(
                    start=d,
                    end=d + timedelta(days=1),
                    summary=summary,
                    description="\n".join(desc_lines),
                    uid=f"{d.isoformat()}:{rid}",
                )
            )
    return events


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: CookidooCasaCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CookidooMealPlanCalendar(coordinator, entry)])


class CookidooMealPlanCalendar(CoordinatorEntity[CookidooCasaCoordinator], CalendarEntity):
    """Cookidoo My Week meal plan calendar (syncs directly to TM7)."""

    _attr_has_entity_name = True
    _attr_name = "Meal Plan"
    _attr_icon = "mdi:calendar-month"
    _attr_supported_features = CalendarEntityFeature.DELETE_EVENT

    def __init__(self, coordinator: CookidooCasaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_meal_plan"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Thermomix TM7 (Cookidoo)",
            manufacturer="Vorwerk",
            model="Thermomix TM7",
            configuration_url="https://cookidoo.thermomix.com",
        )

    @property
    def event(self) -> CalendarEvent | None:
        today = date.today()
        week_days = ((self.coordinator.data or {}).get("week") or {}).get("days") or []
        events = sorted(_parse_day_events(week_days), key=lambda e: e.start)
        for ev in events:
            ev_end = ev.end.date() if isinstance(ev.end, datetime) else ev.end
            if ev_end > today:
                return ev
        return None

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        start_d = start_date.date()
        end_d = end_date.date()
        seen_uids: set[str] = set()
        events: list[CalendarEvent] = []

        # Collect current coordinator week plus additional 7-day spans if requested range extends further.
        days_list: list[dict[str, Any]] = list(
            ((self.coordinator.data or {}).get("week") or {}).get("days") or []
        )
        cur = start_d
        fetched_weeks = 0
        while cur <= end_d and fetched_weeks < 5:
            try:
                res = await self.coordinator.client.get_meal_plan_week(date=cur.isoformat())
                days_list.extend(res.get("days") or [])
            except Exception:
                pass
            cur += timedelta(days=7)
            fetched_weeks += 1

        for ev in _parse_day_events(days_list):
            ev_start = ev.start.date() if isinstance(ev.start, datetime) else ev.start
            ev_end = ev.end.date() if isinstance(ev.end, datetime) else ev.end
            if ev_end <= start_d or ev_start >= end_d:
                continue
            if ev.uid and ev.uid in seen_uids:
                continue
            if ev.uid:
                seen_uids.add(ev.uid)
            events.append(ev)

        return sorted(events, key=lambda e: e.start)

    async def async_delete_event(
        self,
        uid: str,
        recurrence_id: str | None = None,
        recurrence_range: str | None = None,
    ) -> None:
        if ":" not in uid:
            return
        day_str, recipe_id = uid.split(":", 1)
        await self.coordinator.client.remove_planned_meal(recipe_id, date=day_str)
        await self.coordinator.async_request_refresh()
