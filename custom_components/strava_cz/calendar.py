"""Calendar platform for the Strava.cz integration."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import StravaCzCoordinator
from .models import Day, Meal
from .sensor import StravaCzEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: StravaCzCoordinator = entry.runtime_data.coordinator
    async_add_entities([StravaCzCalendar(coordinator)])


def _as_date(value: date | datetime) -> date:
    return dt_util.as_local(value).date() if isinstance(value, datetime) else value


def _main_meal(day: Day) -> Meal | None:
    return day.ordered_main or day.orderable_main or next(iter(day.main_meals), None)


def _event_for_day(day: Day, canteen: str) -> CalendarEvent:
    main = _main_meal(day)
    if not day.is_school_day:
        summary = "Nevaří se"
    elif main is None:
        summary = "Bez oběda"
    else:
        prefix = "Objednáno" if main.is_ordered else "Neobjednáno"
        summary = f"{prefix}: {main.label} - {main.name}"

    lines: list[str] = []
    for meal in day.meals:
        state = "objednáno" if meal.is_ordered else "neobjednáno"
        line = f"{meal.label}: {meal.name} ({meal.price:.0f} Kč, {state})"
        if meal.allergens:
            line += " - alergeny " + ", ".join(
                f"{item.code} {item.name}".strip() for item in meal.allergens
            )
        lines.append(line)
    deadline = main.deadline if main else None
    if deadline:
        lines.append(
            "Objednat do " + deadline.strftime("%d.%m.%Y %H:%M")
        )

    return CalendarEvent(
        summary=summary,
        start=day.date,
        end=day.date + timedelta(days=1),
        location=canteen,
        description="\n".join(lines),
    )


class StravaCzCalendar(StravaCzEntity, CalendarEntity):
    """One all-day event per school day."""

    _attr_translation_key = "menu"
    _attr_icon = "mdi:food"

    def __init__(self, coordinator: StravaCzCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_calendar"

    @property
    def event(self) -> CalendarEvent | None:
        today = dt_util.now().date()
        for day in self.snapshot.days:
            if day.date >= today:
                return _event_for_day(day, self.snapshot.account.canteen_name)
        return None

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        start = _as_date(start_date)
        end = _as_date(end_date)
        return [
            _event_for_day(day, self.snapshot.account.canteen_name)
            for day in self.snapshot.days
            if start <= day.date < end
        ]
