"""Data coordinator for the Strava.cz integration."""

from __future__ import annotations

import logging
from datetime import date, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    StravaCzApiError,
    StravaCzAuthError,
    StravaCzClient,
    StravaCzConnectionError,
    StravaCzError,
)
from .const import (
    CONF_CANTEEN,
    CONF_DAYS_AHEAD,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    DEFAULT_DAYS_AHEAD,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
)
from .models import MenuSnapshot

_LOGGER = logging.getLogger(__name__)


class StravaCzCoordinator(DataUpdateCoordinator[MenuSnapshot]):
    """Fetch the menu and account state on a schedule."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.config_entry = entry
        minutes = int(
            entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MINUTES)
        )
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {entry.data[CONF_USERNAME]}",
            update_interval=timedelta(minutes=minutes),
        )
        self.days_ahead = int(entry.options.get(CONF_DAYS_AHEAD, DEFAULT_DAYS_AHEAD))

    def new_client(self) -> StravaCzClient:
        """Build a client from the config entry."""
        return StravaCzClient(
            self.config_entry.data[CONF_CANTEEN],
            self.config_entry.data[CONF_USERNAME],
            self.config_entry.data[CONF_PASSWORD],
        )

    async def _async_update_data(self) -> MenuSnapshot:
        client = self.new_client()
        try:
            return await client.async_fetch()
        except StravaCzAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except StravaCzConnectionError as err:
            raise UpdateFailed(f"Canteen is unreachable: {err}") from err
        except StravaCzApiError as err:
            raise UpdateFailed(f"Canteen error {err.code}: {err}") from err
        finally:
            await client.close()

    def _find_meal(self, snapshot: MenuSnapshot, day: date, kind: str):
        menu_day = snapshot.day(day)
        return menu_day.meal_by_kind(kind) if menu_day else None

    async def async_set_order(self, day: date, kind: str, count: int) -> MenuSnapshot:
        """Write one order row and verify it against a fresh session."""
        current = self.data
        meal = self._find_meal(current, day, kind) if current else None
        if meal is None:
            raise HomeAssistantError(f"Meal {kind} on {day} is not in the menu")
        if count > 0 and not meal.can_order():
            raise HomeAssistantError(f"Meal {kind} on {day} cannot be ordered now")
        if count == 0 and not meal.can_cancel():
            raise HomeAssistantError(f"Meal {kind} on {day} cannot be cancelled now")

        write_error: StravaCzError | None = None
        client = self.new_client()
        try:
            await client.login()
            await client.order(day, kind, count)
        except StravaCzError as err:
            write_error = err
            _LOGGER.warning("Write for %s %s failed: %s", day, kind, err)
        finally:
            try:
                await client.logout()
            finally:
                await client.close()

        snapshot = await self._verify_state(day, kind, count)
        if snapshot is None:
            if write_error is not None:
                raise HomeAssistantError(str(write_error)) from write_error
            raise HomeAssistantError("The canteen did not confirm the change")
        self.async_set_updated_data(snapshot)
        return snapshot

    async def _verify_state(
        self, day: date, kind: str, count: int
    ) -> MenuSnapshot | None:
        """Read the account in a new session and check the saved count."""
        verify = self.new_client()
        try:
            snapshot = await verify.async_fetch()
        except StravaCzError as err:
            _LOGGER.warning("Verification read failed: %s", err)
            return None
        finally:
            await verify.close()
        meal = self._find_meal(snapshot, day, kind)
        if meal is None or meal.ordered_count != count:
            _LOGGER.warning(
                "Change not confirmed: %s %s expected %s, got %s",
                day,
                kind,
                count,
                meal.ordered_count if meal else None,
            )
            return None
        return snapshot
