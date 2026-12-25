"""Dated product format periods."""

from __future__ import annotations

from datetime import date

from ...catalog_time import contains
from ...data.entities.products import FormatPeriod, PortoProduct
from ...errors import PortoError, PortoErrorCode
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


def fits_format(
    period: FormatPeriod | None,
    *,
    weight: int,
    dimensions: Dimensions | None = None,
) -> bool:
    del weight
    if period is None or dimensions is None or dimensions.thickness is None:
        return True
    return _within(period.thickness, dimensions.thickness)


def reject_outside_format(
    period: FormatPeriod | None,
    *,
    product_id: str,
    weight: int,
    dimensions: Dimensions | None = None,
) -> None:
    if fits_format(period, weight=weight, dimensions=dimensions):
        return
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
