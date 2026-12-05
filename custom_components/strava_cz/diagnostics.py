"""Diagnostics support for the Strava.cz integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_PASSWORD


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics with credentials and session data removed."""
    coordinator = entry.runtime_data.coordinator
    snapshot = coordinator.data
    data = dict(entry.data)
    data[CONF_PASSWORD] = "**REDACTED**"
    return {
        "entry": {
            "data": data,
            "options": dict(entry.options),
            "unique_id": entry.unique_id,
        },
        "account": {
            "name": snapshot.account.name,
            "canteen_number": snapshot.account.canteen_number,
            "canteen_name": snapshot.account.canteen_name,
            "balance": snapshot.account.balance,
            "limit": snapshot.account.limit,
            "currency": snapshot.account.currency,
        },
        "fetched_at": snapshot.fetched_at.isoformat(timespec="seconds"),
        "days": [day.as_dict() for day in snapshot.days],
    }
