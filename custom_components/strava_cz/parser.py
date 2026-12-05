"""Parsers and payload builders for the Strava.cz S4 web API."""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from .const import KIND_LABELS, PLACEHOLDER_NAMES
from .models import Account, Allergen, Day, Meal

_DATE_RE = re.compile(r"^(\d{1,2})[.\-](\d{1,2})[.\-](\d{4})$")
CANTEEN_TZ = ZoneInfo("Europe/Prague")


def parse_date(value: Any) -> date | None:
    """Parse the canteen's dd.mm.yyyy (or dd-mm.yyyy) date."""
    if not isinstance(value, str):
        return None
    match = _DATE_RE.match(value.strip())
    if not match:
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError:
            return None
    day, month, year = (int(part) for part in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_datetime(value: Any) -> datetime | None:
    """Parse an ISO deadline. The canteen uses 9999-12-31 for 'no deadline'."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.year >= 9000:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=CANTEEN_TZ)
    return parsed


def parse_float(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return 0.0
    try:
        return float(value.replace(",", ".").strip())
    except ValueError:
        return 0.0


def parse_int(value: Any) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def parse_allergens(value: Any) -> tuple[Allergen, ...]:
    result: list[Allergen] = []
    if not isinstance(value, list):
        return ()
    for item in value:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            result.append(Allergen(code=str(item[0]), name=str(item[1])))
        elif isinstance(item, str) and item.strip():
            result.append(Allergen(code="", name=item.strip()))
    return tuple(result)


def parse_account(data: dict) -> Account:
    """Build the account from a /api/login response."""
    user = data.get("uzivatel") or {}
    return Account(
        username=str(data.get("jmeno") or user.get("id") or ""),
        name=str(user.get("jmeno") or ""),
        canteen_number=str(data.get("cislo") or ""),
        canteen_name=str(user.get("nazevJidelny") or ""),
        balance=parse_float(user.get("konto")),
        limit=parse_float(user.get("limit")),
        currency=str(user.get("mena") or "Kč"),
        email=str(user.get("email") or ""),
    )


def _is_placeholder(name: str, label: str) -> bool:
    lowered = name.strip().lower()
    if not lowered or lowered == label.strip().lower():
        return True
    return lowered in PLACEHOLDER_NAMES


def parse_menu(data: dict) -> tuple[Day, ...]:
    """Turn an /api/objednavky response into days sorted by date."""
    tables = sorted(
        (key for key in data if key.startswith("table")),
        key=lambda key: int(key[5:] or 0),
    )
    days: dict[date, Day] = {}
    for table in tables:
        rows = data.get(table)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            day_date = parse_date(row.get("datum"))
            name = str(row.get("nazev") or "").strip()
            if day_date is None or not name:
                continue
            kind = str(row.get("druh") or "").strip()
            label = str(row.get("druh_popis") or KIND_LABELS.get(kind, kind))
            if _is_placeholder(name, label):
                continue
            meal = Meal(
                date=day_date,
                kind=kind,
                label=label,
                name=name,
                price=parse_float(row.get("cena")),
                ordered_count=parse_int(row.get("pocet")),
                deadline=parse_datetime(row.get("casKonec")),
                cancel_deadline=parse_datetime(row.get("casOdhlaseni")),
                restriction=str(row.get("omezeni") or ""),
                allergens=parse_allergens(row.get("alergeny")),
                meal_id=parse_int(row.get("id")),
            )
            days.setdefault(day_date, Day(date=day_date)).meals.append(meal)

    order = {kind: index for index, kind in enumerate(("P", "1", "2", "3"))}
    result: list[Day] = []
    for day in days.values():
        day.meals.sort(key=lambda meal: order.get(meal.kind, 99))
        result.append(day)
    result.sort(key=lambda day: day.date)
    return tuple(result)


VFP_ORDERS_TEMPLATE = '''&lt;?xml version="1.0" encoding="UTF-8"?&gt;
  &lt;VFPData&gt;
     &lt;xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:msdata="urn:schemas-microsoft-com:xml-msdata" id="VFPData"&gt;
        &lt;xsd:element name="VFPData" msdata:IsDataSet="true"&gt;
           &lt;xsd:complexType&gt;
              &lt;xsd:choice maxOccurs="unbounded"&gt;
                 &lt;xsd:element name="rozpisobjednavek" minOccurs="0" maxOccurs="unbounded"&gt;
                    &lt;xsd:complexType&gt;
                       &lt;xsd:sequence&gt;
                          &lt;xsd:element name="datum" type="xsd:date" /&gt;
                          &lt;xsd:element name="druh"&gt;
                             &lt;xsd:simpleType&gt;
                                &lt;xsd:restriction base="xsd:string"&gt;
                                   &lt;xsd:maxLength value="1" /&gt;
                                &lt;/xsd:restriction&gt;
                             &lt;/xsd:simpleType&gt;
                          &lt;/xsd:element&gt;
                          &lt;xsd:element name="pocet"&gt;
                             &lt;xsd:simpleType&gt;
                                &lt;xsd:restriction base="xsd:decimal"&gt;
                                   &lt;xsd:totalDigits value="5" /&gt;
                                   &lt;xsd:fractionDigits value="0" /&gt;
                                &lt;/xsd:restriction&gt;
                             &lt;/xsd:simpleType&gt;
                          &lt;/xsd:element&gt;
                       &lt;/xsd:sequence&gt;
                    &lt;/xsd:complexType&gt;
                 &lt;/xsd:element&gt;
              &lt;/xsd:choice&gt;
              &lt;xsd:anyAttribute namespace="http://www.w3.org/XML/1998/namespace" processContents="lax" /&gt;
           &lt;/xsd:complexType&gt;
        &lt;/xsd:element&gt;
     &lt;/xsd:schema&gt;'''


def _escape_xml(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_orders_xml(items: Iterable[tuple[date, str, int]]) -> str:
    """Build the escaped VFP DataSet XML that /api/saveOrders expects.

    The web app sends the whole DataSet document escaped once. A plain XML
    document gets rejected as "Unknown backend error S4".
    """
    rows: list[str] = []
    for day, kind, count in items:
        rows.append(
            "&lt;rozpisobjednavek&gt;\n"
            f"&lt;datum&gt;{_escape_xml(day.isoformat())}&lt;/datum&gt;\n"
            f"&lt;druh&gt;{_escape_xml(kind)}&lt;/druh&gt;\n"
            f"&lt;pocet&gt;{_escape_xml(str(int(count)))}&lt;/pocet&gt;\n"
            "&lt;/rozpisobjednavek&gt;"
        )
    return VFP_ORDERS_TEMPLATE + "".join(rows) + "\n&lt;/VFPData&gt;"
