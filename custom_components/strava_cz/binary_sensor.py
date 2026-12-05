"""Binary sensor platform for the Strava.cz integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import ORDER_DUE_HOURS
from .coordinator import StravaCzCoordinator
from .sensor import StravaCzEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: StravaCzCoordinator = entry.runtime_data.coordinator
    async_add_entities([OrderDueBinarySensor(coordinator)])


class OrderDueBinarySensor(StravaCzEntity, BinarySensorEntity):
    """On when an unordered school day is close to its deadline."""

    _attr_translation_key = "order_due"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: StravaCzCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_order_due"

    def _due_days(self) -> list[tuple[str, str | None]]:
        now = dt_util.now()
        limit = now + timedelta(hours=ORDER_DUE_HOURS)
        result: list[tuple[str, str | None]] = []
        for day in self.coordinator.data.unordered_days(
            now, self.coordinator.days_ahead
        ):
            deadlines = [
                meal.deadline
                for meal in day.main_meals
                if meal.can_order(now) and meal.deadline is not None
            ]
            if deadlines and min(deadlines) <= limit:
                result.append(
                    (day.date.isoformat(), min(deadlines).isoformat(timespec="minutes"))
                )
        return result

    @property
    def is_on(self) -> bool:
        return bool(self._due_days())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        due = self._due_days()
        return {
            "days": [item[0] for item in due],
            "deadlines": [item[1] for item in due],
            "window_hours": ORDER_DUE_HOURS,
        }
