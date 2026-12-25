"""Dated product format periods."""

from __future__ import annotations

from datetime import date

from ...catalog_time import contains
from ...data.entities.products import FormatPeriod, PortoProduct
from ...errors import PortoError, PortoErrorCode
from ...errors.domains.resolution import raise_too_heavy
from ...types import Dimensions


def pick_format(
    product: PortoProduct,
    zone_id: str,
    on: date | None,
) -> FormatPeriod | None:
    hits = [
        period
        for period in product.format
        if zone_id in period.zones and contains(on, period.effective_from, period.effective_to)
    ]
    if len(hits) > 1:
        from ...errors.domains.data import raise_data_invalid

        raise_data_invalid(
            f"Overlapping format periods for {product.id}",
            details={"product_id": product.id, "zone_id": zone_id},
        )
    return hits[0] if hits else None


def format_max_weight(period: FormatPeriod | None) -> int | None:
    if period is None or period.weight is None:
        return None
    return period.weight.max


def fits_format(
    period: FormatPeriod | None,
    *,
    weight: int,
    dimensions: Dimensions | None = None,
) -> bool:
    if period is None:
        return True
    if period.weight and period.weight.max is not None and weight > period.weight.max:
        return False
    if dimensions is None:
        return True
    length = dimensions.length
    width = dimensions.width
    thickness = dimensions.thickness if dimensions.thickness is not None else dimensions.height
    if not _within(period.length, length) or not _within(period.width, width):
        if not (_within(period.length, width) and _within(period.width, length)):
            return False
    if not _within(period.thickness, thickness):
        return False
    if period.length_ratio and width > 0 and (length / width) < period.length_ratio:
        if not (length > 0 and (width / length) >= period.length_ratio):
            return False
    return True


def reject_outside_format(
    period: FormatPeriod | None,
    *,
    product_id: str,
    weight: int,
    dimensions: Dimensions | None = None,
) -> None:
    if fits_format(period, weight=weight, dimensions=dimensions):
        return
    limit = format_max_weight(period)
    if limit is not None and weight > limit:
        raise_too_heavy(
            f"Weight {weight}g exceeds format for {product_id}",
            weight=weight,
            max_weight=limit,
            status_code=422,
        )
    raise PortoError(
        f"Pack exceeds format for {product_id}",
        PortoErrorCode.PORTO_PRODUCT_NOT_FOUND,
        status_code=422,
        details={"product_id": product_id, "weight": weight},
        retryable=False,
    )


def _within(bound: object, value: int) -> bool:
    minimum = getattr(bound, "min", None)
    maximum = getattr(bound, "max", None)
    if minimum is not None and value < minimum:
        return False
    return not (maximum is not None and value > maximum)
