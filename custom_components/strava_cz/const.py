"""Constants for the Strava.cz school canteen integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "strava_cz"
NAME = "Strava.cz školní jídelna"

CONF_CANTEEN = "canteen"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_DAYS_AHEAD = "days_ahead"

DEFAULT_SCAN_INTERVAL_MINUTES = 30
DEFAULT_DAYS_AHEAD = 21
MIN_SCAN_INTERVAL_MINUTES = 10
MAX_SCAN_INTERVAL_MINUTES = 240

DEFAULT_UPDATE_INTERVAL = timedelta(minutes=DEFAULT_SCAN_INTERVAL_MINUTES)

MANUFACTURER = "Strava.cz"
MODEL = "Školní jídelna"

SERVICE_ORDER_MEAL = "order_meal"
SERVICE_CANCEL_MEAL = "cancel_meal"
SERVICE_REFRESH = "refresh"

ATTR_CONFIRM = "confirm"
ATTR_DATE = "date"
ATTR_KIND = "kind"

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

ORDER_DUE_HOURS = 48
