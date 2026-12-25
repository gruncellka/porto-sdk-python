"""Dated format period selection and pack fit."""

from datetime import date

import pytest

from porto_sdk.data.entities.products import FormatBound, FormatPeriod, PortoProduct
from porto_sdk.errors import DataError, PortoError, PortoErrorCode
from porto_sdk.services.resolution.format import (
    fits_format,
    format_max_weight,
    pick_format,
    reject_outside_format,
)
from porto_sdk.types import Dimensions

close = date(2026, 12, 31)
next = date(2027, 1, 1)
start = "2026-01-01"
close_day = "2026-12-31"
next_day = "2027-01-01"


def _product(*periods: FormatPeriod) -> PortoProduct:
    return PortoProduct(id="grossbrief", name="Grossbrief", format=list(periods))


def _period(**kwargs) -> FormatPeriod:
    values = {
        "zones": ["domestic"],
        "effective_from": start,
        "effective_to": next_day,
        "length": FormatBound(100, 353),
        "width": FormatBound(70, 250),
        "thickness": FormatBound(max=20),
        "weight": FormatBound(max=500),
        "length_ratio": 1.4,
    }
    values.update(kwargs)
    return FormatPeriod(**values)


def test_pick_format_follows_half_open_period() -> None:
    product = _product(
        _period(),
        _period(effective_from=next_day, effective_to=None, weight=FormatBound(max=1000)),
    )
    assert pick_format(product, "domestic", close).weight.max == 500
    assert pick_format(product, "domestic", next).weight.max == 1000
    assert pick_format(product, "world", close) is None
    assert format_max_weight(None) is None
    assert format_max_weight(_period(weight=None)) is None
    assert format_max_weight(_period()) == 500


def test_pick_format_rejects_overlapping_periods() -> None:
    product = _product(
        _period(effective_to=None),
        _period(effective_from="2026-06-01", effective_to=None),
    )
    with pytest.raises(DataError):
        pick_format(product, "domestic", close)


def test_fits_format_checks_weight_faces_thickness_and_ratio() -> None:
    period = _period()
    assert fits_format(None, weight=900) is True
    assert fits_format(period, weight=500) is True
    assert fits_format(period, weight=501) is False
    assert fits_format(period, weight=20, dimensions=None) is True
    ok = Dimensions(length=220, width=110, height=5)
    assert fits_format(period, weight=20, dimensions=ok) is True
    swapped = Dimensions(length=80, width=200, height=5)
    assert fits_format(period, weight=20, dimensions=swapped) is True
    thick = Dimensions(length=220, width=110, height=25, thickness=25)
    assert fits_format(period, weight=20, dimensions=thick) is False
    square = Dimensions(length=120, width=120, height=5)
    assert fits_format(period, weight=20, dimensions=square) is False
    short = Dimensions(length=90, width=70, height=5)
    assert fits_format(period, weight=20, dimensions=short) is False


def test_reject_outside_format_maps_weight_and_pack() -> None:
    period = _period()
    reject_outside_format(period, product_id="grossbrief", weight=20)
    with pytest.raises(PortoError) as heavy:
        reject_outside_format(period, product_id="grossbrief", weight=501)
    assert heavy.value.code == PortoErrorCode.PORTO_TOO_HEAVY
    with pytest.raises(PortoError) as pack:
        reject_outside_format(
            period,
            product_id="grossbrief",
            weight=20,
            dimensions=Dimensions(length=220, width=110, height=25, thickness=25),
        )
    assert pack.value.code == PortoErrorCode.PORTO_PRODUCT_NOT_FOUND
