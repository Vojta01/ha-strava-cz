"""Data coordinator for the Strava.cz integration."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    StravaCzApiError,
    StravaCzAuthError,
    StravaCzCanteenOfflineError,
    StravaCzClient,
    StravaCzConnectionError,
    StravaCzError,
    StravaCzInsufficientBalanceError,
    StravaCzServerBusyError,
)
from .const import (
    CONF_CANTEEN,
    CONF_DAYS_AHEAD,
    CONF_LOW_BALANCE_THRESHOLD,
    CONF_ORDER_DUE_HOURS,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    DEFAULT_DAYS_AHEAD,
    DEFAULT_LOW_BALANCE_THRESHOLD,
    DEFAULT_ORDER_DUE_HOURS,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
    KIND_LABELS,
    PORTAL_URL,
)
from .models import Day, Meal, MenuSnapshot

_LOGGER = logging.getLogger(__name__)


def _meal_label(meal: Meal) -> str:
    """Return a human-readable meal label with its name."""
    label = meal.label or KIND_LABELS.get(meal.kind, meal.kind)
    return f"{label} ({meal.name})" if meal.name else label


def _cannot_order_reason(day: date, menu_day: Day, meal: Meal) -> str:
    """Explain in Czech why a meal cannot be ordered."""
    if not menu_day.is_school_day or meal.is_placeholder:
        return (
            f"Jídlo {_meal_label(meal)} na den {day.isoformat()} nelze objednat, "
            "protože se v tento den nevaří."
        )
    if meal.is_soup:
        return (
            f"Polévku ({meal.name}) na den {day.isoformat()} nelze objednat samostatně."
        )
    if "C" in meal.restriction.upper():
        return (
            f"Jídlo {_meal_label(meal)} na den {day.isoformat()} nelze objednat "
            "kvůli omezení jídelny."
        )
    if meal.deadline is not None and meal.deadline <= datetime.now().astimezone():
        return (
            f"Termín pro objednání jídla {_meal_label(meal)} na den {day.isoformat()} "
            f"už vypršel ({meal.deadline.strftime('%d.%m.%Y %H:%M')})."
        )
    return f"Jídlo {_meal_label(meal)} na den {day.isoformat()} teď nelze objednat."


def _cannot_cancel_reason(day: date, meal: Meal) -> str:
    """Explain in Czech why a meal cannot be cancelled."""
    if meal.is_placeholder:
        return (
            f"Jídlo {_meal_label(meal)} na den {day.isoformat()} nelze zrušit, "
            "protože se v tento den nevaří."
        )
    limit = meal.cancel_deadline or meal.deadline
    if limit is not None and limit <= datetime.now().astimezone():
        return (
            f"Termín pro zrušení jídla {_meal_label(meal)} na den {day.isoformat()} "
            f"už vypršel ({limit.strftime('%d.%m.%Y %H:%M')})."
        )
    return f"Jídlo {_meal_label(meal)} na den {day.isoformat()} teď nelze zrušit."


def _format_order_error(err: StravaCzError) -> str:
    """Format a Strava.cz client error as an actionable user message."""
    if isinstance(err, StravaCzInsufficientBalanceError) or (
        isinstance(err, StravaCzApiError) and err.code == 35
    ):
        return (
            "Na účtu jídelny není dost peněz. "
            f"Dobijte zůstatek na {PORTAL_URL} a zkuste to znovu."
        )
    if isinstance(err, StravaCzCanteenOfflineError) or (
        isinstance(err, StravaCzApiError) and err.code == 3002
    ):
        return (
            "Software jídelny je momentálně offline. "
            f"Zkuste to později nebo zkontrolujte stav na {PORTAL_URL}."
        )
    if isinstance(err, StravaCzServerBusyError) or (
        isinstance(err, StravaCzApiError) and err.code == 43
    ):
        return (
            "Server jídelny je přetížený. "
            f"Zkuste to později nebo zkontrolujte stav na {PORTAL_URL}."
        )
    if isinstance(err, StravaCzAuthError) and err.code == 20:
        return (
            "Jídelna odmítla přihlašovací údaje. "
            f"Zkontrolujte účet na {PORTAL_URL} a obnovte přihlášení integrace."
        )
    return f"{err} ({PORTAL_URL})"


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
        self.order_due_hours = int(
            entry.options.get(CONF_ORDER_DUE_HOURS, DEFAULT_ORDER_DUE_HOURS)
        )
        self.low_balance_threshold = float(
            entry.options.get(
                CONF_LOW_BALANCE_THRESHOLD, DEFAULT_LOW_BALANCE_THRESHOLD
            )
        )
        self._write_lock = asyncio.Lock()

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
            if err.code == 20:
                raise ConfigEntryAuthFailed(str(err)) from err
            raise UpdateFailed(f"Canteen auth error {err.code}: {err}") from err
        except StravaCzConnectionError as err:
            raise UpdateFailed(f"Canteen is unreachable: {err}") from err
        except StravaCzApiError as err:
            raise UpdateFailed(f"Canteen error {err.code}: {err}") from err
        finally:
            await client.close()

    def _find_meal(self, snapshot: MenuSnapshot, day: date, kind: str) -> Meal | None:
        menu_day = snapshot.day(day)
        return menu_day.meal_by_kind(kind) if menu_day else None

    async def async_set_order(self, day: date, kind: str, count: int) -> MenuSnapshot:
        """Validate against fresh data, write one order row, and verify in a new session."""
        async with self._write_lock:
            write_error: StravaCzError | None = None
            client = self.new_client()
            try:
                try:
                    await client.login()
                    fresh = await client.fetch_menu()
                except StravaCzError as err:
                    raise HomeAssistantError(_format_order_error(err)) from err

                menu_day = fresh.day(day)
                meal = menu_day.meal_by_kind(kind) if menu_day else None
                if menu_day is None or meal is None:
                    raise HomeAssistantError(
                        f"Jídlo {kind} pro den {day.isoformat()} není v jídelníčku."
                    )

                if count > 0:
                    if meal.ordered_count >= 1:
                        self.async_set_updated_data(fresh)
                        return fresh
                    ordered_main = menu_day.ordered_main
                    if (
                        meal.is_main
                        and ordered_main is not None
                        and ordered_main.kind != kind
                    ):
                        raise HomeAssistantError(
                            f"Na den {day.isoformat()} už je objednané jídlo "
                            f"{_meal_label(ordered_main)}. "
                            "Nejprve ho zrušte nebo použijte službu change_meal."
                        )
                    if not meal.can_order():
                        raise HomeAssistantError(
                            _cannot_order_reason(day, menu_day, meal)
                        )
                elif count == 0:
                    if not meal.is_ordered:
                        self.async_set_updated_data(fresh)
                        return fresh
                    if not meal.can_cancel():
                        raise HomeAssistantError(_cannot_cancel_reason(day, meal))
                else:
                    raise HomeAssistantError(f"Neplatný počet porcí: {count}.")

                try:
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
                    raise HomeAssistantError(
                        _format_order_error(write_error)
                    ) from write_error
                raise HomeAssistantError(
                    "Jídelna nepotvrdila změnu objednávky. "
                    f"Zkontrolujte prosím své objednávky na {PORTAL_URL}."
                )
            self.async_set_updated_data(snapshot)
            return snapshot

    async def async_change_meal(
        self, day: date, from_kind: str, to_kind: str
    ) -> MenuSnapshot:
        """Cancel one main meal and order another in a single saveOrders request."""
        async with self._write_lock:
            write_error: StravaCzError | None = None
            client = self.new_client()
            try:
                try:
                    await client.login()
                    fresh = await client.fetch_menu()
                except StravaCzError as err:
                    raise HomeAssistantError(_format_order_error(err)) from err

                menu_day = fresh.day(day)
                if from_kind == to_kind:
                    meal = menu_day.meal_by_kind(from_kind) if menu_day else None
                    if meal is None:
                        raise HomeAssistantError(
                            f"Jídlo {from_kind} pro den {day.isoformat()} není v jídelníčku."
                        )
                    if meal.is_ordered:
                        self.async_set_updated_data(fresh)
                        return fresh
                    raise HomeAssistantError(
                        f"Jídlo {_meal_label(meal)} na den {day.isoformat()} není objednáno."
                    )

                if menu_day is None:
                    raise HomeAssistantError(
                        f"Den {day.isoformat()} není v jídelníčku."
                    )
                from_meal = menu_day.meal_by_kind(from_kind)
                if from_meal is None:
                    raise HomeAssistantError(
                        f"Původní jídlo {from_kind} pro den {day.isoformat()} není v jídelníčku."
                    )
                to_meal = menu_day.meal_by_kind(to_kind)
                if to_meal is None:
                    raise HomeAssistantError(
                        f"Cílové jídlo {to_kind} pro den {day.isoformat()} není v jídelníčku."
                    )

                if not from_meal.is_ordered:
                    raise HomeAssistantError(
                        f"Původní jídlo {_meal_label(from_meal)} na den {day.isoformat()} "
                        "není objednáno, nelze ho proto zrušit."
                    )
                if not from_meal.can_cancel():
                    raise HomeAssistantError(_cannot_cancel_reason(day, from_meal))

                if to_meal.is_ordered:
                    raise HomeAssistantError(
                        f"Cílové jídlo {_meal_label(to_meal)} na den {day.isoformat()} "
                        "je už objednáno."
                    )
                other_ordered = [
                    meal
                    for meal in menu_day.main_meals
                    if meal.is_ordered and meal.kind != from_kind
                ]
                if other_ordered:
                    conflict = other_ordered[0]
                    raise HomeAssistantError(
                        f"Na den {day.isoformat()} je už objednané jiné hlavní jídlo: "
                        f"{_meal_label(conflict)}. Zkontrolujte prosím objednávky na {PORTAL_URL}."
                    )
                if not to_meal.can_order():
                    raise HomeAssistantError(
                        _cannot_order_reason(day, menu_day, to_meal)
                    )

                try:
                    await client.save_orders([(day, from_kind, 0), (day, to_kind, 1)])
                except StravaCzError as err:
                    write_error = err
                    _LOGGER.warning(
                        "Meal switch for %s (%s -> %s) failed: %s",
                        day,
                        from_kind,
                        to_kind,
                        err,
                    )
            finally:
                try:
                    await client.logout()
                finally:
                    await client.close()

            snapshot = await self._verify_state_multi(
                [(day, from_kind, 0), (day, to_kind, 1)]
            )
            if snapshot is None:
                if write_error is not None:
                    raise HomeAssistantError(
                        "Jídelna nepotvrdila změnu oběda. "
                        f"{_format_order_error(write_error)} "
                        f"Zkontrolujte prosím své objednávky na {PORTAL_URL}."
                    ) from write_error
                raise HomeAssistantError(
                    "Jídelna nepotvrdila změnu oběda. "
                    f"Zkontrolujte prosím své objednávky na {PORTAL_URL}."
                )
            self.async_set_updated_data(snapshot)
            return snapshot

    async def _verify_state(
        self, day: date, kind: str, count: int
    ) -> MenuSnapshot | None:
        """Read the account in a new session and check the saved count."""
        return await self._verify_state_multi([(day, kind, count)])

    async def _verify_state_multi(
        self, expectations: list[tuple[date, str, int]]
    ) -> MenuSnapshot | None:
        """Read the account in a new session and check every expected count."""
        verify = self.new_client()
        try:
            snapshot = await verify.async_fetch()
        except StravaCzError as err:
            _LOGGER.warning("Verification read failed: %s", err)
            return None
        finally:
            await verify.close()
        for day, kind, count in expectations:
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
