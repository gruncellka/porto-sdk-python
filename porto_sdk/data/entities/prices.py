"""
Prices Entity Loader

Handles loading and querying prices entity.
"""

from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any

from ...catalog_time import Period, pick
from .base import BaseEntityLoader


@dataclass
class PortoPricing:
    """
    Pricing model - maps to porto-data/schemas/prices.schema.json product_prices
    """

    product_id: str
    zone: str
    weight_tier: str
    price: int  # cents - current active price
    currency: str | None = None  # ISO 4217; None → provider graph default
    effective_from: str | None = None
    effective_to: str | None = None
    periods: tuple[Period, ...] = ()


class PricesLoader(BaseEntityLoader):
    """
    Loads and manages prices entity

    Handles:
    - Loading prices from JSON (nested structure with price array)
    - Extracting current active price (first entry in price array)
    - Querying prices by product_id, zone, and weight_tier
    """

    def __init__(self, data_path: Path, checksum_map: dict[str, str]):
        super().__init__(data_path, checksum_map)
        self._prices: list[PortoPricing] = []
        self._service_prices: dict[tuple[str, str | None], tuple[Period, ...]] = {}
        self._zoned_service_ids: set[str] = set()

    def load(self, data: dict[str, Any]) -> None:
        """
        Transform prices JSON to PortoPricing objects

        Stores every price period. The first entry stays on ``price`` until a provider date is applied.
        Currency: row override → file unit → None (caller uses provider default).
        """
        product_prices_data = data.get("prices", {}).get("product_prices", [])
        if not product_prices_data:
            product_prices_data = data.get("product_prices", [])
        unit = data.get("unit") or data.get("prices", {}).get("unit") or {}
        file_currency = None
        if isinstance(unit, dict) and unit.get("currency"):
            file_currency = str(unit["currency"]).strip().upper() or None
        self._prices = []

        for pp in product_prices_data:
            periods = _periods(pp.get("price", []))
            first = periods[0] if periods else Period(0, None, None)
            row_currency = pp.get("currency")
            currency = str(row_currency).strip().upper() if row_currency else file_currency

            self._prices.append(
                PortoPricing(
                    product_id=pp["product_id"],
                    zone=pp["zone"],
                    weight_tier=pp["weight_tier"],
                    price=first.amount,
                    currency=currency,
                    effective_from=first.effective_from,
                    effective_to=first.effective_to,
                    periods=tuple(periods),
                )
            )

        # Load service_prices keyed by catalog service id and optional zone
        service_prices_data = data.get("prices", {}).get("service_prices", [])
        self._service_prices = {}
        self._zoned_service_ids = set()
        for sp in service_prices_data:
            self._ingest_service_price_row(sp)

    def get_data(self) -> list[PortoPricing]:
        """Get all prices"""
        return self._prices

    # Query methods specific to prices
    def get_pricing(
        self,
        product_id: str,
        zone_id: str,
        weight_tier: str,
        provider_date: date | None = None,
    ) -> PortoPricing | None:
        """Price row for one cell. ``provider_date`` selects the half-open period."""
        found = next(
            (
                p
                for p in self._prices
                if p.product_id == product_id and p.zone == zone_id and p.weight_tier == weight_tier
            ),
            None,
        )
        if found is None:
            return None
        if provider_date is None:
            return found
        chosen = pick(list(found.periods), provider_date)
        if chosen is None:
            return None
        return replace(
            found,
            price=chosen.amount,
            effective_from=chosen.effective_from,
            effective_to=chosen.effective_to,
        )

    def get_prices_for_product(self, product_id: str) -> list[PortoPricing]:
        """Get all prices for a product"""
        return [p for p in self._prices if p.product_id == product_id]

    def get_prices_for_zone(self, zone_id: str) -> list[PortoPricing]:
        """Get all prices for a zone"""
        return [p for p in self._prices if p.zone == zone_id]

    def get_service_price(
        self,
        service_id: str,
        zone_id: str | None = None,
        provider_date: date | None = None,
    ) -> int | None:
        """
        Get price for a service by catalog id.

        Zoned rows require zone_id. Unzoned rows apply regardless of zone.
        Returns amount in cents, or None if not found.
        """
        if service_id in self._zoned_service_ids:
            if not zone_id:
                return None
            periods = self._service_prices.get((service_id, zone_id))
        else:
            periods = self._service_prices.get((service_id, None))
        if not periods:
            return None
        if provider_date is None:
            return periods[0].amount
        chosen = pick(list(periods), provider_date)
        return chosen.amount if chosen else None

    def load_service_prices(self, data: dict[str, Any]) -> None:
        """Load top-level service_prices file (file_type: service_prices)."""
        for sp in data.get("service_prices", []):
            self._ingest_service_price_row(sp)

    def _ingest_service_price_row(self, sp: dict[str, Any]) -> None:
        service_id = sp.get("service_id")
        price_entries = sp.get("price", [])
        if not service_id or not price_entries:
            return
        zone = sp.get("zone")
        zone_key = str(zone) if zone else None
        self._service_prices[(str(service_id), zone_key)] = tuple(_periods(price_entries))
        if zone_key is not None:
            self._zoned_service_ids.add(str(service_id))


def _periods(entries: list[Any]) -> list[Period]:
    rows: list[Period] = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        amount = item.get("amount", item.get("price", 0))
        start = item.get("effective_from")
        end = item.get("effective_to")
        rows.append(
            Period(
                amount=int(amount or 0),
                effective_from=str(start) if start else None,
                effective_to=str(end) if end else None,
            )
        )
    return rows
