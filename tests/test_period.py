"""Provider dates, period selection, and the 0.2.0 data range."""

from datetime import datetime

from packaging.specifiers import SpecifierSet

from porto_sdk.catalog_time import Period, pick, provider_date


def test_kyiv_crosses_the_year_before_berlin():
    instant = datetime.fromisoformat("2026-12-31T22:30:00+00:00")
    assert provider_date(instant, "Europe/Berlin").isoformat() == "2026-12-31"
    assert provider_date(instant, "Europe/Paris").isoformat() == "2026-12-31"
    assert provider_date(instant, "Europe/Zurich").isoformat() == "2026-12-31"
    assert provider_date(instant, "Europe/Kyiv").isoformat() == "2027-01-01"


def test_summer_offset_is_not_winter_offset():
    winter = datetime.fromisoformat("2026-01-15T23:30:00+00:00")
    summer = datetime.fromisoformat("2026-07-15T21:30:00+00:00")
    assert provider_date(winter, "Europe/Berlin").isoformat() == "2026-01-16"
    assert provider_date(summer, "Europe/Berlin").isoformat() == "2026-07-15"


def test_pick_is_half_open_and_keeps_history():
    from porto_sdk.errors import DataError

    rows = [
        Period(100, "2026-01-01", "2027-01-01"),
        Period(120, "2027-01-01", None),
    ]
    assert pick(rows, datetime.fromisoformat("2026-12-31").date()).amount == 100
    assert pick(rows, datetime.fromisoformat("2027-01-01").date()).amount == 120
    try:
        pick(rows, None)
    except DataError:
        return
    raise AssertionError("two periods without a date must fail")


def test_published_sdk_range_refuses_1_0():
    spec = SpecifierSet(">=0.7.0,<1.0.0")
    assert "0.7.0" in spec
    assert "1.0.0" not in spec


def test_runtime_gate_accepts_published_and_local_1_0():
    from porto_sdk.data.catalog_schema import (
        SUPPORTED_PORTO_DATA_VERSION_MAX_EXCLUSIVE,
        SUPPORTED_PORTO_DATA_VERSION_MIN,
    )

    assert SUPPORTED_PORTO_DATA_VERSION_MIN == "0.7.0"
    assert SUPPORTED_PORTO_DATA_VERSION_MAX_EXCLUSIVE == "2.0.0"
