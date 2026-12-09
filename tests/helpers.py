"""Shared fixtures for the Home Assistant tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from custom_components.strava_cz.models import (
    Account,
    Allergen,
    Day,
    Meal,
    MenuSnapshot,
)


def make_snapshot(
    *, unordered_day: bool = False, deadline_hours: int = 72
) -> MenuSnapshot:
    today = date.today()
    future = datetime.now(ZoneInfo("Europe/Prague")) + timedelta(hours=deadline_hours)
    account = Account(
        username="test.user",
        name="Testovací Strávník",
        canteen_number="7700",
        canteen_name="ZŠ Test",
        balance=84.0,
        limit=0.0,
        currency="Kč",
    )

    def meal(day: date, kind: str, name: str, ordered: int, price: float = 41.0) -> Meal:
        return Meal(
            date=day,
            kind=kind,
            label={"P": "Polévka", "1": "Oběd 1", "2": "Oběd 2"}[kind],
            name=name,
            price=price,
            ordered_count=ordered,
            deadline=future,
            cancel_deadline=future,
            restriction="5E",
            allergens=(Allergen("01", "Obiloviny"),) if kind == "1" else (),
            meal_id=int(kind) if kind.isdigit() else 0,
        )

    days = [
        Day(
            date=today + timedelta(days=1),
            meals=[
                meal(today + timedelta(days=1), "P", "Cibulová s bramborem", 0, 0),
                meal(today + timedelta(days=1), "1", "Vepřové na houbách, rýže", 1),
                meal(today + timedelta(days=1), "2", "Špagety se sýrovou omáčkou", 0),
            ],
        ),
        Day(
            date=today + timedelta(days=2),
            meals=[
                meal(today + timedelta(days=2), "P", "Zeleninová", 0, 0),
                meal(
                    today + timedelta(days=2),
                    "1",
                    "Kuře na paprice, těstoviny",
                    0 if unordered_day else 1,
                ),
                meal(today + timedelta(days=2), "2", "Rizoto se zeleninou", 0),
            ],
        ),
    ]
    return MenuSnapshot(
        account=account,
        days=tuple(days),
        fetched_at=datetime.now(ZoneInfo("Europe/Prague")),
    )


class FakeClient:
    """In-memory stand-in for StravaCzClient."""

    def __init__(self, snapshot: MenuSnapshot) -> None:
        self.snapshot = snapshot
        self.orders: list[tuple[date, str, int]] = []
        self.logged_in = False

    async def async_fetch(self) -> MenuSnapshot:
        return self.snapshot

    async def fetch_menu(self) -> MenuSnapshot:
        return self.snapshot

    async def login(self) -> None:
        self.logged_in = True

    async def logout(self) -> None:
        self.logged_in = False

    async def close(self) -> None:
        return None

    async def save_orders(self, items) -> None:
        for day, kind, count in items:
            self.orders.append((day, kind, count))
            menu_day = self.snapshot.day(day)
            if menu_day is None:
                continue
            meal = menu_day.meal_by_kind(kind)
            if meal is not None:
                meal.ordered_count = count

    async def order(self, day: date, kind: str, count: int = 1) -> None:
        await self.save_orders([(day, kind, count)])
