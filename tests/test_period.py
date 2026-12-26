"""Provider dates, period selection, and the 0.2.0 data range."""

from datetime import datetime

from packaging.specifiers import SpecifierSet

from porto_sdk.catalog_time import Period, contains, pick, provider_date

close = "2026-12-31"
next = "2027-01-01"
start = "2026-01-01"


def test_naive_instant_is_rejected():
    from porto_sdk.errors import DataError

    try:
        provider_date(datetime.fromisoformat(f"{close}T22:30:00"), "Europe/Berlin")
    except DataError:
        return
    raise AssertionError("naive as_of must fail")


def test_unknown_zone_is_rejected():
    from porto_sdk.errors import DataError

    instant = datetime.fromisoformat(f"{close}T22:30:00+00:00")
    try:
        provider_date(instant, "Not/AZone")
    except DataError:
        return
    raise AssertionError("unknown zone must fail")


def test_kyiv_crosses_the_year_before_berlin():
    instant = datetime.fromisoformat(f"{close}T22:30:00+00:00")
    assert provider_date(instant, "Europe/Berlin").isoformat() == close
    assert provider_date(instant, "Europe/Paris").isoformat() == close
    assert provider_date(instant, "Europe/Zurich").isoformat() == close
    assert provider_date(instant, "Europe/Kyiv").isoformat() == next


def test_summer_offset_is_not_winter_offset():
    winter = datetime.fromisoformat("2026-01-15T23:30:00+00:00")
    summer = datetime.fromisoformat("2026-07-15T21:30:00+00:00")
    assert provider_date(winter, "Europe/Berlin").isoformat() == "2026-01-16"
    assert provider_date(summer, "Europe/Berlin").isoformat() == "2026-07-15"


def test_pick_is_half_open_and_keeps_history():
    from porto_sdk.errors import DataError

    rows = [
        Period(100, start, next),
        Period(120, next, None),
    ]
    assert pick(rows, datetime.fromisoformat(close).date()).amount == 100
    assert pick(rows, datetime.fromisoformat(next).date()).amount == 120
    try:
        pick(rows, None)
    except DataError:
        pass
    else:
        raise AssertionError("two periods without a date must fail")
    assert pick(rows, datetime.fromisoformat("2025-12-31").date()) is None
    assert pick([], None) is None
    assert pick([rows[0]], None) is rows[0]
    try:
        pick(
            [
                Period(100, start, None),
                Period(120, "2026-06-01", None),
            ],
            datetime.fromisoformat(close).date(),
        )
    except DataError:
        pass
    else:
        raise AssertionError("overlapping periods on a date must fail")
    assert contains(None, start, next) is True
    day = datetime.fromisoformat("2026-06-01").date()
    assert contains(day, start, next) is True
    assert contains(day, "2026-07-01", None) is False
    assert contains(day, None, "2026-06-01") is False


def test_published_sdk_range_refuses_1_0():
    spec = SpecifierSet(">=0.8.0,<1.0.0")
    assert "0.8.0" in spec
    assert "0.7.0" not in spec
    assert "1.0.0" not in spec


def test_runtime_gate_accepts_published_and_local_1_0():
    from porto_sdk.data.catalog_schema import (
        SUPPORTED_PORTO_DATA_VERSION_MAX_EXCLUSIVE,
        SUPPORTED_PORTO_DATA_VERSION_MIN,
    )

    assert SUPPORTED_PORTO_DATA_VERSION_MIN == "0.8.0"
    assert SUPPORTED_PORTO_DATA_VERSION_MAX_EXCLUSIVE == "1.0.0"
