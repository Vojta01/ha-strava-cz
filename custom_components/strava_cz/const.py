"""Constants for the Strava.cz school canteen integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "strava_cz"
NAME = "Strava.cz školní jídelna"
PORTAL_URL = "https://app.strava.cz"

CONF_CANTEEN = "canteen"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_DAYS_AHEAD = "days_ahead"
CONF_ORDER_DUE_HOURS = "order_due_hours"
CONF_LOW_BALANCE_THRESHOLD = "low_balance_threshold"

DEFAULT_SCAN_INTERVAL_MINUTES = 30
DEFAULT_DAYS_AHEAD = 21
DEFAULT_ORDER_DUE_HOURS = 48
DEFAULT_LOW_BALANCE_THRESHOLD = 100.0
MIN_SCAN_INTERVAL_MINUTES = 10
MAX_SCAN_INTERVAL_MINUTES = 240

DEFAULT_UPDATE_INTERVAL = timedelta(minutes=DEFAULT_SCAN_INTERVAL_MINUTES)

MANUFACTURER = "Strava.cz"
MODEL = "Školní jídelna"

SERVICE_ORDER_MEAL = "order_meal"
SERVICE_CANCEL_MEAL = "cancel_meal"
SERVICE_CHANGE_MEAL = "change_meal"
SERVICE_REFRESH = "refresh"

ATTR_CONFIRM = "confirm"
ATTR_DATE = "date"
ATTR_KIND = "kind"
ATTR_FROM_KIND = "from_kind"
ATTR_TO_KIND = "to_kind"

SOUP_KIND = "P"
MAIN_KINDS = ("1", "2", "3")

KIND_LABELS = {
    "P": "Polévka",
    "1": "Oběd 1",
    "2": "Oběd 2",
    "3": "Oběd 3",
}

WEEKDAYS_CS = (
    "pondělí",
    "úterý",
    "středa",
    "čtvrtek",
    "pátek",
    "sobota",
    "neděle",
)

PLACEHOLDER_NAMES = {
    "nevaří se",
    "nevarime",
    "státní svátek",
    "statni svatek",
    "prázdniny",
    "prazdniny",
}

ORDER_DUE_HOURS = DEFAULT_ORDER_DUE_HOURS
