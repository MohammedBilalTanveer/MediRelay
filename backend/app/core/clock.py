"""The single business-date provider (DOMAIN_RULES C4).

Services receive a `Clock` via dependency injection and pass `as_of` into pure algorithms.
Nothing else in the backend may call `date.today()` or `datetime.now()` for business logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Protocol

from starlette.requests import Request

from app.core.config import Settings


class Clock(Protocol):
    @property
    def is_fixed(self) -> bool: ...

    def today(self) -> date:
        """Business date used as `as_of` for every calculation."""
        ...

    def now(self) -> datetime:
        """Real UTC timestamp for audit/created_at fields."""
        ...


@dataclass(frozen=True, slots=True)
class FixedClock:
    """Deterministic business date (demo/test mode); timestamps stay real UTC."""

    business_date: date

    @property
    def is_fixed(self) -> bool:
        return True

    def today(self) -> date:
        return self.business_date

    def now(self) -> datetime:
        return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class SystemClock:
    @property
    def is_fixed(self) -> bool:
        return False

    def today(self) -> date:
        return datetime.now(UTC).date()

    def now(self) -> datetime:
        return datetime.now(UTC)


def build_clock(settings: Settings) -> Clock:
    if settings.app_business_date is not None:
        return FixedClock(settings.app_business_date)
    return SystemClock()


def get_clock(request: Request) -> Clock:
    clock: Clock = request.app.state.clock
    return clock
