"""Sensor platform for the Strava.cz integration."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import StravaCzCoordinator
from .models import Day, Meal, MenuSnapshot


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: StravaCzCoordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            BalanceSensor(coordinator),
            MealSensor(coordinator, "today"),
            MealSensor(coordinator, "next"),
            UnorderedDaysSensor(coordinator),
            NextDeadlineSensor(coordinator),
            UpcomingDaysSensor(coordinator),
        ]
    )


class StravaCzEntity(CoordinatorEntity[StravaCzCoordinator]):
    """Common base for the account entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: StravaCzCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.data.account.display_name,
            manufacturer=MANUFACTURER,
            model=MODEL,
            configuration_url="https://app.strava.cz",
        )

    @property
    def snapshot(self) -> MenuSnapshot:
        return self.coordinator.data


class BalanceSensor(StravaCzEntity, SensorEntity):
    """Account balance in CZK."""

    _attr_translation_key = "balance"
    _attr_icon = "mdi:wallet"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator: StravaCzCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_balance"

    @property
    def native_value(self) -> float:
        return round(self.snapshot.account.balance, 2)

    @property
    def native_unit_of_measurement(self) -> str:
        return self.snapshot.account.currency

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        account = self.snapshot.account
        return {
            "account": account.display_name,
            "canteen": account.canteen_name,
            "canteen_number": account.canteen_number,
            "limit": account.limit,
            "updated": self.snapshot.fetched_at.isoformat(timespec="seconds"),
        }


def _meal_for_sensor(day: Day | None) -> Meal | None:
    if day is None or not day.is_school_day:
        return None
    return day.ordered_main or day.orderable_main or next(iter(day.main_meals), None)


def _meal_attributes(day: Day | None, meal: Meal | None) -> dict[str, Any]:
    if day is None:
        return {"date": None, "menu": []}
    attributes: dict[str, Any] = {
        "date": day.date.isoformat(),
        "is_school_day": day.is_school_day,
        "menu": [item.as_dict() for item in day.meals],
    }
    if meal is not None:
        attributes.update(
            {
                "kind": meal.kind,
                "label": meal.label,
                "price": meal.price,
                "ordered": meal.is_ordered,
                "can_order": meal.can_order(),
                "can_cancel": meal.can_cancel(),
                "allergens": [item.name for item in meal.allergens],
                "deadline": (
                    meal.deadline.isoformat(timespec="minutes")
                    if meal.deadline
                    else None
                ),
            }
        )
    return attributes


class MealSensor(StravaCzEntity, SensorEntity):
    """The meal for today or for the next school day."""

    _attr_icon = "mdi:silverware-fork-knife"

    def __init__(self, coordinator: StravaCzCoordinator, mode: str) -> None:
        super().__init__(coordinator)
        self._mode = mode
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{mode}_meal"
        self._attr_translation_key = (
            "today_meal" if mode == "today" else "next_meal"
        )

    def _day(self) -> Day | None:
        now = dt_util.now()
        if self._mode == "today":
            return self.snapshot.day(now.date())
        today = now.date()
        for day in self.snapshot.upcoming(now):
            if day.date > today:
                return day
        return None

    @property
    def native_value(self) -> str:
        day = self._day()
        if day is None:
            return "Mimo jídelníček"
        if not day.is_school_day:
            return "Nevaří se"
        meal = _meal_for_sensor(day)
        if meal is None:
            return "Neuvedeno"
        prefix = "Objednáno" if meal.is_ordered else "Neobjednáno"
        return f"{prefix}: {meal.name}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        day = self._day()
        return _meal_attributes(day, _meal_for_sensor(day))


class UnorderedDaysSensor(StravaCzEntity, SensorEntity):
    """How many school days have no main meal ordered."""

    _attr_translation_key = "unordered_days"
    _attr_icon = "mdi:calendar-alert"
    _attr_native_unit_of_measurement = "dní"

    def __init__(self, coordinator: StravaCzCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_unordered_days"

    def _days(self) -> list[Day]:
        return self.snapshot.unordered_days(
            dt_util.now(), self.coordinator.days_ahead
        )

    @property
    def native_value(self) -> int:
        return len(self._days())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "days": [day.date.isoformat() for day in self._days()],
            "days_ahead": self.coordinator.days_ahead,
        }


class NextDeadlineSensor(StravaCzEntity, SensorEntity):
    """The nearest ordering deadline for an unordered day."""

    _attr_translation_key = "next_deadline"
    _attr_icon = "mdi:clock-alert-outline"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: StravaCzCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_next_deadline"

    @property
    def native_value(self) -> datetime | None:
        deadline = self.snapshot.next_deadline(
            dt_util.now(), self.coordinator.days_ahead
        )
        if deadline is None:
            return None
        return dt_util.as_local(deadline)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        deadline = self.snapshot.next_deadline(
            dt_util.now(), self.coordinator.days_ahead
        )
        return {
            "deadline": deadline.isoformat(timespec="minutes") if deadline else None,
            "unordered_days": len(
                self.snapshot.unordered_days(
                    dt_util.now(), self.coordinator.days_ahead
                )
            ),
        }


class UpcomingDaysSensor(StravaCzEntity, SensorEntity):
    """Upcoming menu days with the ordered main meal."""

    _attr_translation_key = "upcoming_days"
    _attr_icon = "mdi:calendar-month"
    _attr_native_unit_of_measurement = "dní"

    def __init__(self, coordinator: StravaCzCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_upcoming_days"

    def _days(self) -> list[Day]:
        now = dt_util.now()
        limit = now.date() + timedelta(days=self.coordinator.days_ahead)
        return [
            day
            for day in self.snapshot.upcoming(now)
            if day.date <= limit
        ]

    @property
    def native_value(self) -> int:
        return len(self._days())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "days": [day.as_dict() for day in self._days()],
            "days_ahead": self.coordinator.days_ahead,
        }
