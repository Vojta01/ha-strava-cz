"""Home Assistant integration tests.

These tests need the Home Assistant test harness and run in CI. Locally they
are skipped when Home Assistant is not installed.
"""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("homeassistant")
pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)

from custom_components.strava_cz.api import StravaCzAuthError
from custom_components.strava_cz.const import (
    CONF_CANTEEN,
    CONF_DAYS_AHEAD,
    CONF_LOW_BALANCE_THRESHOLD,
    CONF_ORDER_DUE_HOURS,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    DOMAIN,
    SERVICE_CANCEL_MEAL,
    SERVICE_CHANGE_MEAL,
    SERVICE_ORDER_MEAL,
)
from custom_components.strava_cz.coordinator import (
    StravaCzCoordinator,
)
from tests.helpers import FakeClient, make_snapshot

ENTRY_DATA = {
    CONF_CANTEEN: "7700",
    CONF_USERNAME: "test.user",
    CONF_PASSWORD: "secret",
}
ENTRY_OPTIONS = {CONF_SCAN_INTERVAL: 30, CONF_DAYS_AHEAD: 21}


async def _setup_entry(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, snapshot,
) -> tuple[MockConfigEntry, FakeClient]:
    fake = FakeClient(snapshot)
    monkeypatch.setattr(
        StravaCzCoordinator, "new_client", lambda self: fake
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Testovací Strávník - ZŠ Test",
        data=ENTRY_DATA,
        options=ENTRY_OPTIONS,
        unique_id="7700:test.user",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, fake


def _entity_id(hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str):
    registry = er.async_get(hass)
    return registry.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")


@pytest.mark.asyncio
async def test_setup_and_unload(hass: HomeAssistant, monkeypatch) -> None:
    entry, _ = await _setup_entry(hass, monkeypatch, make_snapshot())

    assert entry.state is ConfigEntryState.LOADED
    balance_id = _entity_id(hass, entry, "sensor", "balance")
    assert balance_id is not None
    assert float(hass.states.get(balance_id).state) == 84.0

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


@pytest.mark.asyncio
async def test_sensor_states(hass: HomeAssistant, monkeypatch) -> None:
    entry, _ = await _setup_entry(
        hass, monkeypatch, make_snapshot(unordered_day=True)
    )

    next_meal_id = _entity_id(hass, entry, "sensor", "next_meal")
    next_meal = hass.states.get(next_meal_id)
    assert "Objednáno" in next_meal.state
    assert next_meal.attributes["date"]

    unordered_id = _entity_id(hass, entry, "sensor", "unordered_days")
    unordered = hass.states.get(unordered_id)
    assert int(unordered.state) == 1

    upcoming_id = _entity_id(hass, entry, "sensor", "upcoming_days")
    upcoming = hass.states.get(upcoming_id)
    assert int(upcoming.state) >= 1
    days = upcoming.attributes["days"]
    assert days
    assert days[0]["date"]
    assert days[0]["weekday"]
    assert "ordered" in days[0]

    due_id = _entity_id(hass, entry, "binary_sensor", "order_due")
    due = hass.states.get(due_id)
    assert due.state == "off"


@pytest.mark.asyncio
async def test_order_due_binary_sensor(hass: HomeAssistant, monkeypatch) -> None:
    entry, _ = await _setup_entry(
        hass,
        monkeypatch,
        make_snapshot(unordered_day=True, deadline_hours=24),
    )
    due_id = _entity_id(hass, entry, "binary_sensor", "order_due")
    assert hass.states.get(due_id).state == "on"


@pytest.mark.asyncio
async def test_order_service_requires_confirm(hass: HomeAssistant, monkeypatch) -> None:
    _entry, fake = await _setup_entry(hass, monkeypatch, make_snapshot())
    target = (date.today() + timedelta(days=2)).isoformat()

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_ORDER_MEAL,
            {"date": target, "kind": "2", "confirm": False},
            blocking=True,
        )
    assert fake.orders == []


@pytest.mark.asyncio
async def test_order_and_cancel_service(hass: HomeAssistant, monkeypatch) -> None:
    entry, fake = await _setup_entry(
        hass, monkeypatch, make_snapshot(unordered_day=True)
    )
    target = date.today() + timedelta(days=2)

    response = await hass.services.async_call(
        DOMAIN,
        SERVICE_ORDER_MEAL,
        {"date": target.isoformat(), "kind": "1", "confirm": True},
        blocking=True,
        return_response=True,
    )
    assert response["count"] == 1
    assert response["balance"] == 84.0
    assert fake.orders == [(target, "1", 1)]

    unordered_id = _entity_id(hass, entry, "sensor", "unordered_days")
    assert int(hass.states.get(unordered_id).state) == 0

    response = await hass.services.async_call(
        DOMAIN,
        SERVICE_CANCEL_MEAL,
        {"date": target.isoformat(), "kind": "1", "confirm": True},
        blocking=True,
        return_response=True,
    )
    assert response["count"] == 0
    assert fake.orders[-1] == (target, "1", 0)


@pytest.mark.asyncio
async def test_order_service_returns_meal_name(hass: HomeAssistant, monkeypatch) -> None:
    _entry, _fake = await _setup_entry(
        hass, monkeypatch, make_snapshot(unordered_day=True)
    )
    target = date.today() + timedelta(days=2)

    response = await hass.services.async_call(
        DOMAIN,
        SERVICE_ORDER_MEAL,
        {"date": target.isoformat(), "kind": "1", "confirm": True},
        blocking=True,
        return_response=True,
    )

    assert response["meal"] == "Kuře na paprice, těstoviny"
    assert response["balance"] == 84.0


@pytest.mark.asyncio
async def test_order_already_ordered_is_noop(hass: HomeAssistant, monkeypatch) -> None:
    _entry, fake = await _setup_entry(hass, monkeypatch, make_snapshot())
    target = date.today() + timedelta(days=1)

    response = await hass.services.async_call(
        DOMAIN,
        SERVICE_ORDER_MEAL,
        {"date": target.isoformat(), "kind": "1", "confirm": True},
        blocking=True,
        return_response=True,
    )

    assert response["count"] == 1
    assert fake.orders == []


@pytest.mark.asyncio
async def test_order_rejects_another_main_meal(hass: HomeAssistant, monkeypatch) -> None:
    _entry, fake = await _setup_entry(
        hass, monkeypatch, make_snapshot(unordered_day=False)
    )
    target = date.today() + timedelta(days=1)

    with pytest.raises(HomeAssistantError, match="už je objednané"):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_ORDER_MEAL,
            {"date": target.isoformat(), "kind": "2", "confirm": True},
            blocking=True,
        )

    assert fake.orders == []


@pytest.mark.asyncio
async def test_change_meal_service(hass: HomeAssistant, monkeypatch) -> None:
    _entry, fake = await _setup_entry(hass, monkeypatch, make_snapshot())
    target = date.today() + timedelta(days=1)

    response = await hass.services.async_call(
        DOMAIN,
        SERVICE_CHANGE_MEAL,
        {
            "date": target.isoformat(),
            "from_kind": "1",
            "to_kind": "2",
            "confirm": True,
        },
        blocking=True,
        return_response=True,
    )

    assert response["from_meal"] == "Vepřové na houbách, rýže"
    assert response["to_meal"] == "Špagety se sýrovou omáčkou"
    assert fake.orders == [(target, "1", 0), (target, "2", 1)]


@pytest.mark.asyncio
async def test_low_balance_binary_sensor(hass: HomeAssistant, monkeypatch) -> None:
    entry, _ = await _setup_entry(hass, monkeypatch, make_snapshot())
    low_id = _entity_id(hass, entry, "binary_sensor", "low_balance")
    state = hass.states.get(low_id)

    assert state.state == "on"
    assert state.attributes["balance"] == 84.0
    assert state.attributes["threshold"] == 100.0


@pytest.mark.asyncio
async def test_options_flow_updates_entry(hass: HomeAssistant, monkeypatch) -> None:
    entry, _ = await _setup_entry(hass, monkeypatch, make_snapshot())
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_SCAN_INTERVAL: 45,
            CONF_DAYS_AHEAD: 14,
            CONF_ORDER_DUE_HOURS: 24,
            CONF_LOW_BALANCE_THRESHOLD: 50,
        },
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_ORDER_DUE_HOURS] == 24
    assert entry.options[CONF_LOW_BALANCE_THRESHOLD] == 50


@pytest.mark.asyncio
async def test_calendar_range_is_half_open(hass: HomeAssistant, monkeypatch) -> None:
    from homeassistant.util import dt as dt_util

    from custom_components.strava_cz.calendar import StravaCzCalendar

    entry, _ = await _setup_entry(hass, monkeypatch, make_snapshot())
    target = date.today() + timedelta(days=1)
    start = dt_util.start_of_local_day(target)
    end = start + timedelta(days=1)

    calendar = StravaCzCalendar(entry.runtime_data.coordinator)
    events = await calendar.async_get_events(hass, start, end)

    assert len(events) == 1
    assert events[0].start == target


@pytest.mark.asyncio
async def test_config_flow_creates_entry(hass: HomeAssistant) -> None:
    snapshot = make_snapshot()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] is FlowResultType.FORM

    with patch(
        "custom_components.strava_cz.api.StravaCzClient.async_fetch",
        new=AsyncMock(return_value=snapshot),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_CANTEEN: " 7700 ",
                CONF_USERNAME: " test.user ",
                CONF_PASSWORD: "secret",
            },
        )

        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "confirm"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"confirm": True}
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"].startswith("Testovací Strávník")
    assert result["data"][CONF_CANTEEN] == "7700"
    assert result["data"][CONF_USERNAME] == "test.user"


@pytest.mark.asyncio
async def test_config_flow_cancel_confirm_creates_no_entry(hass: HomeAssistant) -> None:
    snapshot = make_snapshot()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    with patch(
        "custom_components.strava_cz.api.StravaCzClient.async_fetch",
        new=AsyncMock(return_value=snapshot),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_CANTEEN: "7700",
                CONF_USERNAME: "test.user",
                CONF_PASSWORD: "secret",
            },
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"confirm": False}
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "user_cancelled"
    assert not hass.config_entries.async_entries(DOMAIN)


@pytest.mark.asyncio
async def test_config_flow_reports_bad_credentials(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    with patch(
        "custom_components.strava_cz.api.StravaCzClient.async_fetch",
        new=AsyncMock(side_effect=StravaCzAuthError("bad", 20)),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_CANTEEN: "7700",
                CONF_USERNAME: "test.user",
                CONF_PASSWORD: "wrong",
            },
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
