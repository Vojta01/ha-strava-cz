"""Config flow for the Strava.cz integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    StravaCzAuthError,
    StravaCzCanteenOfflineError,
    StravaCzClient,
    StravaCzConnectionError,
    StravaCzError,
)
from .const import (
    ATTR_CONFIRM,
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
    MAX_SCAN_INTERVAL_MINUTES,
    MIN_SCAN_INTERVAL_MINUTES,
)
from .models import MenuSnapshot

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CANTEEN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        ),
        vol.Required(CONF_USERNAME): TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)

STEP_CONFIRM_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIRM, default=False): BooleanSelector(),
    }
)


async def _validate(hass: HomeAssistant, data: dict[str, Any]) -> MenuSnapshot:
    client = StravaCzClient(
        str(data[CONF_CANTEEN]).strip(),
        str(data[CONF_USERNAME]).strip(),
        str(data[CONF_PASSWORD]),
        session=async_get_clientsession(hass),
    )
    return await client.async_fetch()


async def _try_validate(
    hass: HomeAssistant, data: dict[str, Any]
) -> tuple[MenuSnapshot | None, str | None]:
    try:
        return await _validate(hass, data), None
    except StravaCzAuthError:
        return None, "invalid_auth"
    except StravaCzCanteenOfflineError:
        return None, "canteen_offline"
    except StravaCzConnectionError:
        return None, "cannot_connect"
    except StravaCzError as err:
        _LOGGER.debug("Validation failed: %s", err)
        return None, "unknown"


class StravaCzConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup of one canteen account."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize one config flow."""
        super().__init__()
        self._pending_data: dict[str, Any] | None = None
        self._pending_snapshot: MenuSnapshot | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> StravaCzOptionsFlow:
        return StravaCzOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            cleaned = {
                CONF_CANTEEN: str(user_input[CONF_CANTEEN]).strip(),
                CONF_USERNAME: str(user_input[CONF_USERNAME]).strip(),
                CONF_PASSWORD: str(user_input[CONF_PASSWORD]),
            }
            snapshot, error = await _try_validate(self.hass, cleaned)
            if error or snapshot is None:
                errors["base"] = error or "unknown"
            else:
                self._pending_data = cleaned
                self._pending_snapshot = snapshot
                await self.async_set_unique_id(
                    f"{cleaned[CONF_CANTEEN]}:{cleaned[CONF_USERNAME]}"
                )
                self._abort_if_unique_id_configured()
                return await self.async_step_confirm()
        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
        )

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._pending_data is None or self._pending_snapshot is None:
            return self.async_abort(reason="unknown")
        if user_input is not None:
            if not user_input.get(ATTR_CONFIRM):
                self._pending_data = None
                self._pending_snapshot = None
                return self.async_abort(reason="user_cancelled")
            account = self._pending_snapshot.account
            title = account.display_name
            if account.canteen_name:
                title = f"{title} - {account.canteen_name}"
            data = self._pending_data
            self._pending_data = None
            self._pending_snapshot = None
            return self.async_create_entry(
                title=title,
                data=data,
                options={
                    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL_MINUTES,
                    CONF_DAYS_AHEAD: DEFAULT_DAYS_AHEAD,
                    CONF_ORDER_DUE_HOURS: DEFAULT_ORDER_DUE_HOURS,
                    CONF_LOW_BALANCE_THRESHOLD: DEFAULT_LOW_BALANCE_THRESHOLD,
                },
            )
        account = self._pending_snapshot.account
        return self.async_show_form(
            step_id="confirm",
            data_schema=STEP_CONFIRM_SCHEMA,
            description_placeholders={
                "name": account.display_name,
                "canteen": account.canteen_name,
                "balance": f"{account.balance:.2f}",
                "currency": account.currency,
            },
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is None:
            return self.async_abort(reason="unknown")
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            _snapshot, error = await _try_validate(self.hass, data)
            if error:
                errors["base"] = error
            else:
                self.hass.config_entries.async_update_entry(entry, data=data)
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            description_placeholders={
                CONF_CANTEEN: entry.data[CONF_CANTEEN],
                CONF_USERNAME: entry.data[CONF_USERNAME],
            },
            errors=errors,
        )


class StravaCzOptionsFlow(OptionsFlowWithReload):
    """Options for polling and the order overview."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=options.get(
                        CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MINUTES
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL_MINUTES,
                        max=MAX_SCAN_INTERVAL_MINUTES,
                        step=5,
                        mode=NumberSelectorMode.SLIDER,
                        unit_of_measurement="min",
                    )
                ),
                vol.Required(
                    CONF_DAYS_AHEAD,
                    default=options.get(CONF_DAYS_AHEAD, DEFAULT_DAYS_AHEAD),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=7,
                        max=60,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="dní",
                    )
                ),
                vol.Required(
                    CONF_ORDER_DUE_HOURS,
                    default=options.get(
                        CONF_ORDER_DUE_HOURS, DEFAULT_ORDER_DUE_HOURS
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=1,
                        max=168,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="h",
                    )
                ),
                vol.Required(
                    CONF_LOW_BALANCE_THRESHOLD,
                    default=options.get(
                        CONF_LOW_BALANCE_THRESHOLD, DEFAULT_LOW_BALANCE_THRESHOLD
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=5000,
                        step=10,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="Kč",
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
