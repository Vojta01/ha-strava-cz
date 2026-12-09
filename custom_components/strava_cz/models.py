"""Data models for the Strava.cz integration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .const import KIND_LABELS, MAIN_KINDS, PLACEHOLDER_NAMES, WEEKDAYS_CS


@dataclass(slots=True, frozen=True)
class Allergen:
    """One declared allergen."""

    code: str
    name: str

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "name": self.name}


@dataclass(slots=True)
class Meal:
    """One meal row from the canteen menu."""

    date: date
    kind: str
    name: str
    price: float
    ordered_count: int
    deadline: datetime | None
    cancel_deadline: datetime | None
    restriction: str
    allergens: tuple[Allergen, ...]
    meal_id: int
    label: str = ""

    @property
    def is_soup(self) -> bool:
        return self.kind == "P"

    @property
    def is_main(self) -> bool:
        return self.kind in MAIN_KINDS

    @property
    def is_ordered(self) -> bool:
        return self.ordered_count > 0

    @property
    def is_placeholder(self) -> bool:
        return self.name.strip().lower() in PLACEHOLDER_NAMES

    def can_order(self, now: datetime | None = None) -> bool:
        """Return True when the canteen should accept a new order."""
        if self.is_soup or self.is_placeholder:
            return False
        if "C" in self.restriction.upper():
            return False
        current = now or datetime.now().astimezone()
        return self.deadline is None or self.deadline > current

    def can_cancel(self, now: datetime | None = None) -> bool:
        """Return True when the canteen should accept a cancellation."""
        if not self.is_ordered or self.is_placeholder:
            return False
        current = now or datetime.now().astimezone()
        limit = self.cancel_deadline or self.deadline
        return limit is None or limit > current

    def as_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "kind": self.kind,
            "label": self.label or KIND_LABELS.get(self.kind, self.kind),
            "name": self.name,
            "price": self.price,
            "ordered": self.is_ordered,
            "ordered_count": self.ordered_count,
            "can_order": self.can_order(),
            "can_cancel": self.can_cancel(),
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "cancel_deadline": (
                self.cancel_deadline.isoformat() if self.cancel_deadline else None
            ),
            "restriction": self.restriction,
            "allergens": [item.as_dict() for item in self.allergens],
        }


@dataclass(slots=True)
class Day:
    """One day of the menu."""

    date: date
    meals: list[Meal] = field(default_factory=list)

    @property
    def main_meals(self) -> list[Meal]:
        return [meal for meal in self.meals if meal.is_main]

    @property
    def is_school_day(self) -> bool:
        return any(
            meal.is_main and not meal.is_placeholder for meal in self.meals
        )

    @property
    def ordered_main(self) -> Meal | None:
        for meal in self.meals:
            if meal.is_main and meal.is_ordered:
                return meal
        return None

    @property
    def orderable_main(self) -> Meal | None:
        for meal in self.meals:
            if meal.can_order():
                return meal
        return None

    def meal_by_kind(self, kind: str) -> Meal | None:
        for meal in self.meals:
            if meal.kind == kind:
                return meal
        return None

    def as_dict(self) -> dict:
        ordered = self.ordered_main
        return {
            "date": self.date.isoformat(),
            "weekday": WEEKDAYS_CS[self.date.weekday()],
            "is_school_day": self.is_school_day,
            "ordered": (
                {
                    "kind": ordered.kind,
                    "label": ordered.label,
                    "name": ordered.name,
                }
                if ordered is not None
                else None
            ),
            "meals": [meal.as_dict() for meal in self.meals],
        }


@dataclass(slots=True, frozen=True)
class Account:
    """Logged-in diner and their canteen account."""

    username: str
    name: str
    canteen_number: str
    canteen_name: str
    balance: float
    limit: float
    currency: str
    email: str = ""

    @property
    def display_name(self) -> str:
        return self.name or self.username


@dataclass(slots=True)
class MenuSnapshot:
    """One complete read of the canteen account."""

    account: Account
    days: tuple[Day, ...]
    fetched_at: datetime

    def day(self, value: date) -> Day | None:
        for day in self.days:
            if day.date == value:
                return day
        return None

    def upcoming(self, now: datetime | None = None) -> list[Day]:
        current = (now or datetime.now().astimezone()).date()
        return [day for day in self.days if day.date >= current]

    def unordered_days(
        self, now: datetime | None = None, days_ahead: int = 21
    ) -> list[Day]:
        """Return school days with no main meal ordered and a future deadline."""
        current = now or datetime.now().astimezone()
        limit = current.date() + timedelta(days=days_ahead)
        result: list[Day] = []
        for day in self.days:
            if day.date < current.date() or day.date > limit:
                continue
            if not day.is_school_day:
                continue
            if day.ordered_main is not None:
                continue
            if any(meal.can_order(current) for meal in day.main_meals):
                result.append(day)
        return result

    def next_deadline(
        self, now: datetime | None = None, days_ahead: int = 21
    ) -> datetime | None:
        current = now or datetime.now().astimezone()
        deadlines = [
            meal.deadline
            for day in self.unordered_days(current, days_ahead)
            for meal in day.main_meals
            if meal.can_order(current) and meal.deadline is not None
        ]
        return min(deadlines) if deadlines else None
