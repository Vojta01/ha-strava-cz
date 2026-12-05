"""The Strava.cz school canteen integration."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service

from .const import (
    ATTR_CONFIRM,
    ATTR_DATE,
    ATTR_KIND,
    DOMAIN,
    MAIN_KINDS,
    SERVICE_CANCEL_MEAL,
    SERVICE_ORDER_MEAL,
    SERVICE_REFRESH,
)
from .coordinator import StravaCzCoordinator
from .models import MenuSnapshot

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_MEAL_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DATE): cv.date,
        vol.Required(ATTR_KIND): vol.In(MAIN_KINDS),
        vol.Required(ATTR_CONFIRM): cv.boolean,
        vol.Optional("entry_id"): cv.string,
    }
)


@dataclass
class StravaCzRuntimeData:
    """Objects shared by the platforms of one config entry."""

    coordinator: StravaCzCoordinator


type StravaCzConfigEntry = ConfigEntry[StravaCzRuntimeData]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register the integration services once."""
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: StravaCzConfigEntry) -> bool:
    """Set up one canteen account."""
    coordinator = StravaCzCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = StravaCzRuntimeData(coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: StravaCzConfigEntry) -> bool:
    """Unload one canteen account."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload_entry(
    hass: HomeAssistant, entry: StravaCzConfigEntry
) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _get_coordinator(hass: HomeAssistant, entry_id: str | None) -> StravaCzCoordinator:
    entries = hass.config_entries.async_entries(DOMAIN)
    if entry_id:
        for entry in entries:
            if entry.entry_id == entry_id:
                return _loaded_coordinator(entry)
        raise HomeAssistantError(f"Config entry {entry_id} was not found")
    loaded = [
        entry for entry in entries if entry.state is ConfigEntryState.LOADED
    ]
    if len(loaded) == 1:
        return _loaded_coordinator(loaded[0])
    if len(entries) == 1:
        return _loaded_coordinator(entries[0])
    raise HomeAssistantError(
        "More canteen accounts are configured. Pass entry_id in the service call."
    )


def _loaded_coordinator(entry: ConfigEntry) -> StravaCzCoordinator:
    runtime = getattr(entry, "runtime_data", None)
    if runtime is None:
        raise HomeAssistantError("The canteen account is not loaded")
    return runtime.coordinator


def _check_confirm(call: ServiceCall) -> None:
    if call.data.get(ATTR_CONFIRM) is not True:
        raise HomeAssistantError(
            "Set confirm: true in the service call. The canteen will not change "
            "without an explicit confirmation."
        )


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_ORDER_MEAL):
        return

    async def _set_meal(call: ServiceCall, count: int) -> dict[str, Any]:
        _check_confirm(call)
        day: date = call.data[ATTR_DATE]
        kind: str = call.data[ATTR_KIND]
        coordinator = _get_coordinator(hass, call.data.get("entry_id"))
        snapshot: MenuSnapshot = await coordinator.async_set_order(day, kind, count)
        return {
            "date": day.isoformat(),
            "kind": kind,
            "count": count,
            "balance": snapshot.account.balance,
            "currency": snapshot.account.currency,
        }

    async def _order_meal(call: ServiceCall) -> dict[str, Any]:
        return await _set_meal(call, 1)

    async def _cancel_meal(call: ServiceCall) -> dict[str, Any]:
        return await _set_meal(call, 0)

    async def _refresh(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data.get("entry_id"))
        await coordinator.async_request_refresh()

    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_ORDER_MEAL,
        _order_meal,
        schema=_MEAL_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_CANCEL_MEAL,
        _cancel_meal,
        schema=_MEAL_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH,
        _refresh,
        schema=vol.Schema({vol.Optional("entry_id"): cv.string}),
    )
