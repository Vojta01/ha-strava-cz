"""Tests for the Strava.cz API client."""

from __future__ import annotations

import json
from datetime import date

import pytest

from custom_components.strava_cz.api import (
    StravaCzApiError,
    StravaCzAuthError,
    StravaCzClient,
    StravaCzConnectionError,
)

LOGIN_RESPONSE = {
    "sid": "TESTSID01",
    "s5url": "",
    "cislo": "7700",
    "jmeno": "test.user",
    "zustatPrihlasen": False,
    "ignoreCert": False,
    "uzivatel": {
        "jmeno": "Testovací Strávník",
        "konto": "84",
        "limit": "0.00",
        "mena": "Kč",
        "nazevJidelny": "ZŠ Test",
        "email": "",
    },
}

MENU_RESPONSE = {
    "table0": [
        {
            "datum": "07.12.2026",
            "druh": "P",
            "druh_popis": "Polévka",
            "nazev": "Cibulová s bramborem",
            "cena": "0",
            "pocet": 0,
            "omezeni": "B",
            "casKonec": "9999-12-31T00:00:00",
            "casOdhlaseni": "9999-12-31T00:00:00",
            "alergeny": [],
            "id": 0,
        },
        {
            "datum": "07.12.2026",
            "druh": "1",
            "druh_popis": "Oběd 1",
            "nazev": "Vepřové na houbách, rýže",
            "cena": "41.00",
            "pocet": 1,
            "omezeni": "5E",
            "casKonec": "2026-12-03T01:00:00",
            "casOdhlaseni": "2026-12-03T01:00:00",
            "alergeny": [["01", "Obiloviny"]],
            "id": 1,
        },
    ],
    "table1": [
        {
            "datum": "08.12.2026",
            "druh": "2",
            "druh_popis": "Oběd 2",
            "nazev": "Špagety se sýrovou omáčkou",
            "cena": "41.00",
            "pocet": 0,
            "omezeni": "5E",
            "casKonec": "2026-12-07T14:10:00",
            "casOdhlaseni": "2026-12-07T14:10:00",
            "alergeny": [],
            "id": 2,
        }
    ],
}


class FakeClient(StravaCzClient):
    """Client whose transport is a scripted list of responses."""

    def __init__(self, responses, **kwargs):
        super().__init__("7700", "test.user", "secret", **kwargs)
        self.responses = {key: list(value) for key, value in responses.items()}
        self.calls: list[tuple[str, dict]] = []

    async def _raw_post(self, endpoint: str, payload: dict) -> tuple[int, str]:
        self.calls.append((endpoint, payload))
        queue = self.responses[endpoint]
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, Exception):
            raise item
        status, body = item
        return status, json.dumps(body) if not isinstance(body, str) else body


def ok(body: dict) -> list[tuple[int, dict]]:
    return [(200, body)]


@pytest.mark.asyncio
async def test_login_parses_account() -> None:
    client = FakeClient({"login": ok(LOGIN_RESPONSE)})
    account = await client.login()

    assert client.is_logged_in
    assert account.name == "Testovací Strávník"
    assert account.balance == 84.0
    assert account.currency == "Kč"
    assert account.canteen_name == "ZŠ Test"
    payload = client.calls[0][1]
    assert payload["cislo"] == "7700"
    assert payload["jmeno"] == "test.user"
    assert payload["heslo"] == "secret"
    assert payload["environment"] == "W"


@pytest.mark.asyncio
async def test_fetch_menu_returns_snapshot() -> None:
    client = FakeClient(
        {"login": ok(LOGIN_RESPONSE), "objednavky": ok(MENU_RESPONSE)}
    )
    snapshot = await client.fetch_menu()

    assert len(snapshot.days) == 2
    assert snapshot.days[0].date == date(2026, 12, 7)
    assert snapshot.days[0].meals[0].kind == "P"
    assert snapshot.days[0].meals[1].ordered_count == 1
    assert snapshot.days[1].meals[0].kind == "2"
    objednavky_payload = client.calls[-1][1]
    assert objednavky_payload["sid"] == "TESTSID01"
    assert objednavky_payload["s5url"] == ""


@pytest.mark.asyncio
async def test_save_orders_sends_vfpdata_xml() -> None:
    client = FakeClient(
        {
            "login": ok(LOGIN_RESPONSE),
            "objednavky": ok(MENU_RESPONSE),
            "saveOrders": ok({"state": "ok"}),
        }
    )
    await client.order(date(2026, 12, 8), "2", 1)

    endpoint, payload = client.calls[-1]
    assert endpoint == "saveOrders"
    assert payload["sid"] == "TESTSID01"
    assert payload["url"] == ""
    xml = payload["xml"]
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
    # The menu must be loaded in the same session before the save.
    assert [call[0] for call in client.calls] == [
        "login",
        "objednavky",
        "saveOrders",
    ]


@pytest.mark.asyncio
async def test_invalid_credentials_raise_auth_error() -> None:
    body = {"state": "error", "number": 20, "message": "Wrong password"}
    client = FakeClient({"login": [(555, body)]})

    with pytest.raises(StravaCzAuthError) as err:
        await client.login()
    assert err.value.code == 20


@pytest.mark.asyncio
async def test_expired_session_logs_in_again() -> None:
    expired = {"state": "error", "number": 15, "message": "Session expired"}
    client = FakeClient(
        {
            "login": ok(LOGIN_RESPONSE),
            "objednavky": [(555, expired), (200, MENU_RESPONSE)],
        }
    )
    snapshot = await client.fetch_menu()

    assert len(snapshot.days) == 2
    assert [call[0] for call in client.calls] == ["login", "objednavky", "login", "objednavky"]


@pytest.mark.asyncio
async def test_timeout_raises_connection_error() -> None:
    client = FakeClient(
        {"login": [TimeoutError()]},
        retries=0,
    )

    with pytest.raises(StravaCzConnectionError):
        await client.login()


@pytest.mark.asyncio
async def test_logout_clears_session() -> None:
    client = FakeClient(
        {"login": ok(LOGIN_RESPONSE), "logOut": [(200, "true")]}
    )
    await client.login()
    await client.logout()

    assert not client.is_logged_in
    assert client.calls[-1][0] == "logOut"


@pytest.mark.asyncio
async def test_login_plain_text_is_api_error() -> None:
    client = FakeClient({"login": [(200, "<html>maintenance</html>")]})

    with pytest.raises(StravaCzApiError):
        await client.login()


@pytest.mark.asyncio
async def test_http_200_error_envelope_is_auth_error() -> None:
    body = {"state": "error", "number": 15, "message": "Session expired"}
    client = FakeClient({"login": [(200, body)]})

    with pytest.raises(StravaCzAuthError) as err:
        await client.login()
    assert err.value.code == 15


@pytest.mark.asyncio
async def test_save_orders_reloads_menu_after_session_expiry() -> None:
    expired = {"state": "error", "number": 15, "message": "Session expired"}
    login2 = {
        **LOGIN_RESPONSE,
        "sid": "TESTSID02",
        "s5url": "https://s5.example/api",
    }
    client = FakeClient(
        {
            "login": [(200, LOGIN_RESPONSE), (200, login2)],
            "objednavky": ok(MENU_RESPONSE),
            "saveOrders": [(555, expired), (200, {"state": "ok"})],
        }
    )

    await client.order(date(2026, 12, 8), "2", 1)

    assert [call[0] for call in client.calls] == [
        "login",
        "objednavky",
        "saveOrders",
        "login",
        "objednavky",
        "saveOrders",
    ]
    final_payload = client.calls[-1][1]
    assert final_payload["sid"] == "TESTSID02"
    assert final_payload["url"] == "https://s5.example/api"
    assert "s5url" not in final_payload


@pytest.mark.asyncio
async def test_change_payload_contains_both_rows() -> None:
    client = FakeClient(
        {
            "login": ok(LOGIN_RESPONSE),
            "objednavky": ok(MENU_RESPONSE),
            "saveOrders": ok({"state": "ok"}),
        }
    )
    await client.save_orders(
        [(date(2026, 12, 8), "1", 0), (date(2026, 12, 8), "2", 1)]
    )

    xml = client.calls[-1][1]["xml"]
    assert xml.count("&lt;rozpisobjednavek&gt;") == 2
    assert "&lt;druh&gt;1&lt;/druh&gt;" in xml
    assert "&lt;druh&gt;2&lt;/druh&gt;" in xml
    assert "&lt;pocet&gt;0&lt;/pocet&gt;" in xml
    assert "&lt;pocet&gt;1&lt;/pocet&gt;" in xml
