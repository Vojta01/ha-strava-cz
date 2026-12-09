"""Async client for the unofficial app.strava.cz (S4) web API."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Iterable
from datetime import date, datetime
from typing import Any

import aiohttp

from .models import Account, MenuSnapshot
from .parser import build_orders_xml, parse_account, parse_menu

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://app.strava.cz"
DEFAULT_TIMEOUT = 120
DEFAULT_RETRIES = 2
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
)


class StravaCzError(Exception):
    """Base error for the Strava.cz client."""


class StravaCzConnectionError(StravaCzError):
    """The canteen server could not be reached."""


class StravaCzAuthError(StravaCzError):
    """The username, password, or session is not valid."""

    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


class StravaCzApiError(StravaCzError):
    """The canteen answered with an error envelope."""

    def __init__(self, message: str, code: int | None = None, endpoint: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.endpoint = endpoint


class StravaCzInsufficientBalanceError(StravaCzApiError):
    """The canteen refused the order for money."""


class StravaCzCanteenOfflineError(StravaCzApiError):
    """The canteen's own control software is offline."""


class StravaCzServerBusyError(StravaCzApiError):
    """The canteen server asked us to slow down."""


class StravaCzClient:
    """Small async client for one canteen account."""

    def __init__(
        self,
        canteen: str,
        username: str,
        password: str,
        *,
        session: aiohttp.ClientSession | None = None,
        # The web app accepts EN and CS, but the S4 backend consistently
        # answers lang=CS with a 504 after 90 s. lang=EN is fast and the
        # canteen still returns Czech labels and meal names.
        language: str = "EN",
        base_url: str = BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
    ) -> None:
        self._canteen = str(canteen)
        self._username = username
        self._password = password
        self._language = language
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._retries = max(0, retries)
        self._session = session
        self._owns_session = session is None
        self._sid: str | None = None
        self._s5url = ""
        self._menu_loaded = False
        self.account: Account | None = None

    async def __aenter__(self) -> StravaCzClient:
        await self._ensure_session()
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.close()

    @property
    def is_logged_in(self) -> bool:
        return self._sid is not None

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=self._timeout, connect=20)
            )
            self._owns_session = True
        return self._session

    async def close(self) -> None:
        if self._session is not None and self._owns_session and not self._session.closed:
            await self._session.close()
        self._session = None

    async def _raw_post(self, endpoint: str, payload: dict) -> tuple[int, str]:
        session = await self._ensure_session()
        headers = {
            "Content-Type": "text/plain;charset=UTF-8",
            "Accept": "application/json, text/plain, */*",
            "Origin": self._base_url,
            "Referer": f"{self._base_url}/",
            "User-Agent": USER_AGENT,
        }
        url = f"{self._base_url}/api/{endpoint}"
        async with session.post(
            url,
            data=json.dumps(payload, ensure_ascii=False),
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=self._timeout, connect=20),
        ) as response:
            return response.status, await response.text()

    def _error_from_body(self, body: str, endpoint: str) -> StravaCzError:
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            return StravaCzApiError(
                f"Neočekávaná odpověď serveru ({body[:80]!r})", endpoint=endpoint
            )
        if not isinstance(data, dict):
            return StravaCzApiError(
                f"Neočekávaná odpověď serveru ({body[:80]!r})", endpoint=endpoint
            )
        number = data.get("number")
        message = str(data.get("message") or "Neznámá chyba jídelny")
        if number == 15:
            return StravaCzAuthError(message, code=15)
        if number == 20:
            return StravaCzAuthError(message, code=20)
        if number == 35:
            return StravaCzInsufficientBalanceError(message, code=35, endpoint=endpoint)
        if number == 3002:
            return StravaCzCanteenOfflineError(message, code=3002, endpoint=endpoint)
        if number == 43:
            return StravaCzServerBusyError(message, code=43, endpoint=endpoint)
        return StravaCzApiError(message, code=number, endpoint=endpoint)

    async def _request(self, endpoint: str, payload: dict) -> Any:
        last_error: Exception | None = None
        for attempt in range(self._retries + 1):
            try:
                status, body = await self._raw_post(endpoint, payload)
            except (TimeoutError, aiohttp.ClientError) as err:
                last_error = err
                if attempt < self._retries:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                raise StravaCzConnectionError(
                    f"Server jídelny neodpověděl: {err.__class__.__name__}"
                ) from err

            if status == 200:
                try:
                    parsed = json.loads(body)
                except json.JSONDecodeError:
                    return body
                if isinstance(parsed, dict) and parsed.get("state") == "error":
                    raise self._error_from_body(body, endpoint)
                return parsed

            if status == 555:
                raise self._error_from_body(body, endpoint)

            if status in (502, 503, 504) and attempt < self._retries:
                last_error = StravaCzApiError(
                    f"Server jídelny vrátil HTTP {status}", code=status, endpoint=endpoint
                )
                await asyncio.sleep(2.0 * (attempt + 1))
                continue

            raise StravaCzApiError(
                f"Server jídelny vrátil HTTP {status}", code=status, endpoint=endpoint
            )

        raise StravaCzApiError(
            f"Server jídelny neodpověděl: {last_error}", endpoint=endpoint
        )

    def _session_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Attach current session fields to an authenticated request payload."""
        data = {
            **payload,
            "sid": self._sid,
            "url": self._s5url,
            "lang": self._language,
            "ignoreCert": "false",
        }
        # Only refresh s5url for endpoints that use it.  saveOrders and
        # logOut did not receive this field before the session-retry fix.
        if "s5url" in payload:
            data["s5url"] = self._s5url
        return data

    async def login(self) -> Account:
        """Open a new session and store the account."""
        data = await self._request(
            "login",
            {
                "cislo": self._canteen,
                "jmeno": self._username,
                "heslo": self._password,
                "zustatPrihlasen": False,
                "environment": "W",
                "lang": self._language,
            },
        )
        if not isinstance(data, dict):
            raise StravaCzApiError("Server nevrátil přihlášení", endpoint="login")
        if data.get("state") == "error":
            raise self._error_from_body(json.dumps(data), "login")
        sid = data.get("sid")
        if not sid:
            raise StravaCzApiError("Server nevrátil session id", endpoint="login")
        self._sid = str(sid)
        self._s5url = str(data.get("s5url") or "")
        self._menu_loaded = False
        self.account = parse_account(data)
        _LOGGER.debug(
            "Přihlášen účet %s, jídelna %s", self.account.name, self._canteen
        )
        return self.account

    async def logout(self) -> None:
        """Close the session; failures are ignored."""
        if self._sid is None:
            return
        try:
            await self._request(
                "logOut",
                self._session_payload({"cislo": self._canteen}),
            )
        except StravaCzError as err:
            _LOGGER.debug("Odhlášení selhalo: %s", err)
        finally:
            self._sid = None
            self._menu_loaded = False

    async def _authed_request(
        self,
        endpoint: str,
        payload: dict[str, Any],
        retry_auth: bool = True,
    ) -> Any:
        if self._sid is None:
            await self.login()
        try:
            return await self._request(endpoint, self._session_payload(payload))
        except StravaCzAuthError as err:
            if err.code != 15 or not retry_auth:
                raise
            _LOGGER.debug("Session vypršela, přihlašuji znovu")
            await self.login()
            return await self._request(endpoint, self._session_payload(payload))

    async def fetch_menu(self) -> MenuSnapshot:
        """Log in if needed and read the current menu and orders."""
        if self.account is None or self._sid is None:
            await self.login()
        data = await self._authed_request(
            "objednavky",
            {
                "cislo": self._canteen,
                "s5url": self._s5url,
                "konto": 0,
                "podminka": "",
            },
        )
        if not isinstance(data, dict):
            raise StravaCzApiError("Server nevrátil jídelníček", endpoint="objednavky")
        days = parse_menu(data)
        self._menu_loaded = True
        return MenuSnapshot(
            account=self.account,  # type: ignore[arg-type]
            days=days,
            fetched_at=datetime.now(),
        )

    async def save_orders(self, items: Iterable[tuple[date, str, int]]) -> Any:
        """Write the given (day, kind, count) rows in one saveOrders call."""
        # The S4 backend only applies the DataSet to a session that already
        # loaded the menu. Without this read, saveOrders answers "true" and
        # changes nothing.
        if not self._menu_loaded:
            await self.fetch_menu()
        xml = build_orders_xml(items)
        payload = {"cislo": self._canteen, "xml": xml}
        try:
            return await self._authed_request("saveOrders", payload, retry_auth=False)
        except StravaCzAuthError as err:
            if err.code != 15:
                raise
            _LOGGER.debug(
                "Session vypršela při zápisu, obnovuji přihlášení a jídelníček"
            )
            await self.login()
            await self.fetch_menu()
            return await self._authed_request("saveOrders", payload, retry_auth=False)

    async def order(self, day: date, kind: str, count: int = 1) -> Any:
        """Order (count=1) or cancel (count=0) one meal."""
        if self._sid is None:
            await self.login()
        return await self.save_orders([(day, kind, int(count))])

    async def async_fetch(self) -> MenuSnapshot:
        """Read the menu in a fresh session and log out afterwards."""
        try:
            await self.login()
            return await self.fetch_menu()
        finally:
            await self.logout()
