"""Unit tests for Strava.cz payload parsing and meal rules."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.strava_cz.models import Allergen, Meal
from custom_components.strava_cz.parser import (
    build_orders_xml,
    parse_account,
    parse_allergens,
    parse_date,
    parse_datetime,
    parse_float,
    parse_int,
    parse_menu,
)

TZ = ZoneInfo("Europe/Prague")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("07.12.2026", date(2026, 12, 7)),
        ("07-12.2026", date(2026, 12, 7)),
        ("garbage", None),
        ("32.13.2026", None),
    ],
)
def test_parse_date(value, expected):
    assert parse_date(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("9999-12-31T00:00:00", None),
        ("", None),
        ("garbage", None),
        ("2026-12-07T14:10:00", datetime(2026, 12, 7, 14, 10, tzinfo=TZ)),
    ],
)
def test_parse_datetime(value, expected):
    assert parse_datetime(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [("41.00", 41.0), ("41,50", 41.5), (41, 41.0), ("garbage", 0.0)],
)
def test_parse_float(value, expected):
    assert parse_float(value) == expected


@pytest.mark.parametrize(("value", "expected"), [("2", 2), ("3.0", 3), ("garbage", 0), (None, 0)])
def test_parse_int(value, expected):
    assert parse_int(value) == expected


def test_parse_allergens():
    assert parse_allergens([["04", "Ryby"], "  Mléko  ", "", "  ", []]) == (
        Allergen(code="04", name="Ryby"),
        Allergen(code="", name="Mléko"),
    )
    assert parse_allergens(None) == ()


def test_parse_account_login_payload():
    account = parse_account(
        {
            "cislo": "7700",
            "jmeno": "123456789",
            "uzivatel": {
                "jmeno": "Testovací Strávník",
                "konto": "84",
                "limit": "0.00",
                "mena": "Kč",
                "nazevJidelny": "ZŠ Test",
                "email": "",
            },
        }
    )
    assert account.username == "123456789"
    assert account.canteen_number == "7700"
    assert account.canteen_name == "ZŠ Test"
    assert account.name == "Testovací Strávník"
    assert account.balance == 84.0
    assert account.limit == 0.0
    assert account.currency == "Kč"
    assert account.email == ""


@pytest.fixture
def menu_payload():
    def row(day, kind, label, name, price, count):
        return {
            "datum": day,
            "druh": kind,
            "druh_popis": label,
            "nazev": name,
            "cena": price,
            "pocet": count,
            "casKonec": "2026-12-07T14:10:00",
            "casOdhlaseni": "2026-12-07T15:10:00",
        }

    return {
        "table1": [
            row("08.12.2026", "2", "Oběd 2", "Těstoviny", "41,50", "1"),
            row("08.12.2026", "P", "Polévka", "Zeleninová polévka", "0", "0"),
            row("08.12.2026", "1", "Oběd 1", "Rizoto", "41.00", "0"),
        ],
        "table": [
            row("07.12.2026", "2", "Oběd 2", "Oběd 2", "42", "0"),
            row("07.12.2026", "2", "Oběd 2", "Brambory", "42", "0"),
            row("07.12.2026", "1", "Oběd 1", "Čočka", "40", "1"),
            row("07.12.2026", "P", "Polévka", "Hrachová polévka", "0", "0"),
        ],
    }


def test_parse_menu_sorts_days_and_meals_and_skips_placeholder(menu_payload):
    days = parse_menu(menu_payload)
    assert [day.date for day in days] == [date(2026, 12, 7), date(2026, 12, 8)]
    assert [[meal.kind for meal in day.meals] for day in days] == [
        ["P", "1", "2"],
        ["P", "1", "2"],
    ]
    assert [[meal.name for meal in day.meals] for day in days] == [
        ["Hrachová polévka", "Čočka", "Brambory"],
        ["Zeleninová polévka", "Rizoto", "Těstoviny"],
    ]
    assert all(not day.meals[0].is_main for day in days)
    assert all(meal.is_main for day in days for meal in day.meals[1:])
    selected = days[1].meals[2]
    assert selected.price == 41.5
    assert selected.ordered_count == 1
    assert selected.deadline == datetime(2026, 12, 7, 14, 10, tzinfo=TZ)
    assert selected.cancel_deadline == datetime(2026, 12, 7, 15, 10, tzinfo=TZ)


def test_build_orders_xml_exact_wire_format():
    xml = build_orders_xml([(date(2026, 12, 8), "2", 1)])
    assert xml.startswith('&lt;?xml version="1.0" encoding="UTF-8"?&gt;')
    assert "&lt;xsd:schema" in xml
    assert (
        "&lt;rozpisobjednavek&gt;\n"
        "&lt;datum&gt;2026-12-08&lt;/datum&gt;\n"
        "&lt;druh&gt;2&lt;/druh&gt;\n"
        "&lt;pocet&gt;1&lt;/pocet&gt;\n"
        "&lt;/rozpisobjednavek&gt;"
    ) in xml
    assert xml.endswith("\n&lt;/VFPData&gt;")
    assert xml.count("&lt;rozpisobjednavek&gt;") == 1
    assert "<rozpisobjednavek>" not in xml


@pytest.fixture
def meal_factory():
    def make_meal(**overrides):
        values = {
            "date": date(2026, 12, 8),
            "kind": "1",
            "name": "Rizoto",
            "price": 41.0,
            "ordered_count": 0,
            "deadline": datetime(2026, 12, 6, 12, tzinfo=TZ),
            "cancel_deadline": datetime(2026, 12, 6, 12, tzinfo=TZ),
            "restriction": "",
            "allergens": (),
            "meal_id": 1,
        }
        values.update(overrides)
        return Meal(**values)

    return make_meal


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"kind": "P"}, False),
        ({"restriction": "ABC"}, False),
        ({"deadline": datetime(2026, 12, 4, 12, tzinfo=TZ)}, False),
        ({}, True),
    ],
)
def test_meal_can_order(meal_factory, overrides, expected):
    assert (
        meal_factory(**overrides).can_order(datetime(2026, 12, 5, 12, tzinfo=TZ))
        is expected
    )


@pytest.mark.parametrize(("ordered_count", "expected"), [(0, False), (1, True)])
def test_meal_can_cancel(meal_factory, ordered_count, expected):
    meal = meal_factory(ordered_count=ordered_count)
    assert meal.can_cancel(datetime(2026, 12, 5, 12, tzinfo=TZ)) is expected
