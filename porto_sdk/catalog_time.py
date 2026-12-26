"""Provider-date selection for date-only catalog rows.

``as_of`` is an aware instant. The provider zone turns it into a provider date.
Comparison is half-open on that date. The catalog does not store an hour.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from .errors.domains.data import raise_data_invalid


@dataclass(frozen=True)
class Period:
    amount: int
    effective_from: str | None
    effective_to: str | None


def provider_date(instant: datetime, zone: str) -> date:
    """Calendar date of ``instant`` in the provider zone. Naive values are rejected."""
    if instant.tzinfo is None or instant.tzinfo.utcoffset(instant) is None:
        raise_data_invalid("as_of must be timezone-aware", details={"as_of": str(instant)})
    try:
        zoned = instant.astimezone(ZoneInfo(zone))
    except Exception:
        raise_data_invalid(f"Unknown timezone: {zone}", details={"timezone": zone})
    return zoned.date()


def contains(provider_date: date | None, start: str | None, end: str | None) -> bool:
    """Half-open provider-date interval. A missing date does not filter."""
    if provider_date is None:
        return True
    if start:
        if provider_date < date.fromisoformat(start):
            return False
    if end:
        if provider_date >= date.fromisoformat(end):
            return False
    return True


def pick(periods: list[Period], provider_date: date | None) -> Period | None:
    """The one period that contains ``provider_date``. Two matches are invalid data."""
    if provider_date is None:
        if len(periods) > 1:
            raise_data_invalid(
                "Overlapping price periods",
                details={"effective_from": [row.effective_from for row in periods]},
            )
        return periods[0] if periods else None
    hits = [row for row in periods if contains(provider_date, row.effective_from, row.effective_to)]
    if len(hits) > 1:
        raise_data_invalid(
            "Overlapping price periods",
            details={"effective_from": [row.effective_from for row in hits]},
        )
    return hits[0] if hits else None
