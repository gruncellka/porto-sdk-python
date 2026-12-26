"""Price period loading and provider-date selection."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from porto_sdk.catalog_time import Period, pick
from porto_sdk.data.entities.prices import PricesLoader
from porto_sdk.data.loader import PortoDataLoader

close = date(2026, 12, 31)
after = date(2027, 1, 1)
start = "2026-01-01"


def _json(path: str, *parts: str) -> dict:
    return json.loads(Path(path).joinpath(*parts).read_text(encoding="utf-8"))


def _amount(periods: list, on: date) -> int | None:
    rows = [
        Period(
            amount=int(item.get("amount", item.get("price", 0)) or 0),
            effective_from=item.get("effective_from"),
            effective_to=item.get("effective_to"),
        )
        for item in periods
        if isinstance(item, dict)
    ]
    chosen = pick(rows, on)
    return chosen.amount if chosen else None


def _catalog(path: str) -> PortoDataLoader:
    return PortoDataLoader(path, provider="deutschepost")


def test_catalog_product_prices_follow_provider_date(porto_data_path: str) -> None:
    raw = _json(porto_data_path, "providers", "deutschepost", "prices", "products.json")
    row = next(
        item
        for item in raw["product_prices"]
        if item["product_id"] == "standardbrief"
        and item["zone"] == "domestic"
        and item["weight_tier"] == "W0020"
    )
    loader = _catalog(porto_data_path)
    loader.provider_date = close
    before = loader.get_price_by_product_zone_weight_tier("standardbrief", "domestic", "W0020")
    loader.provider_date = after
    later = loader.get_price_by_product_zone_weight_tier("standardbrief", "domestic", "W0020")
    assert before is not None and later is not None
    assert before.price == _amount(row["price"], close)
    assert later.price == _amount(row["price"], after)
    assert before.currency == str(raw["unit"]["currency"]).upper()
    loader.provider_date = date(2025, 1, 1)
    assert loader.get_price_by_product_zone_weight_tier("standardbrief", "domestic", "W0020") is None
    assert loader.get_price_by_product_zone_weight_tier("missing", "domestic", "W0020") is None


def test_catalog_service_prices_follow_provider_date(porto_data_path: str) -> None:
    raw = _json(porto_data_path, "providers", "deutschepost", "prices", "services.json")
    domestic = next(
        item
        for item in raw["service_prices"]
        if item["service_id"] == "einschreiben" and item.get("zone") == "domestic"
    )
    loader = _catalog(porto_data_path)
    loader.provider_date = close
    assert loader.get_service_price("einschreiben", "domestic") == _amount(domestic["price"], close)
    assert loader.get_service_price("einschreiben") is None
    assert loader.get_service_price("einschreiben", "missing") is None
    assert loader.get_service_price("unknown") is None


def test_prices_loader_skips_bad_rows() -> None:
    loader = PricesLoader(Path("/tmp"), {})
    loader.load(
        {
            "product_prices": [
                {
                    "product_id": "example",
                    "zone": "domestic",
                    "weight_tier": "W0020",
                    "price": [
                        "skip",
                        {
                            "amount": 10,
                            "effective_from": start,
                            "effective_to": "2027-01-01",
                        },
                        {"price": 12, "effective_from": "2027-01-01"},
                    ],
                },
                {
                    "product_id": "blank",
                    "zone": "domestic",
                    "weight_tier": "W0020",
                    "price": [],
                },
            ],
            "prices": {
                "service_prices": [
                    {"service_id": "missing"},
                    {
                        "service_id": "addon",
                        "zone": "domestic",
                        "price": [{"amount": 3, "effective_from": start}],
                    },
                ]
            },
        }
    )
    loader.load_service_prices(
        {
            "service_prices": [
                {
                    "service_id": "plain",
                    "price": [{"amount": 4, "effective_from": start}],
                }
            ]
        }
    )

    assert len(loader.get_data()) == 2
    assert loader.get_prices_for_product("example")[0].price == 10
    assert loader.get_prices_for_zone("domestic")
    assert loader.get_pricing("example", "domestic", "W0020") is not None
    assert loader.get_pricing("example", "domestic", "W0020").price == 10
    assert loader.get_pricing("missing", "domestic", "W0020") is None
    assert loader.get_pricing("example", "domestic", "W0020", close).price == 10
    assert loader.get_pricing("example", "domestic", "W0020", after).price == 12
    assert loader.get_pricing("example", "domestic", "W0020", date(2025, 1, 1)) is None
    assert loader.get_pricing("blank", "domestic", "W0020").price == 0
    assert loader.get_service_price("addon") is None
    assert loader.get_service_price("addon", "domestic") == 3
    assert loader.get_service_price("addon", "world") is None
    assert loader.get_service_price("plain") == 4
    assert loader.get_service_price("plain", None, date(2026, 6, 1)) == 4
    assert loader.get_service_price("plain", None, date(2025, 1, 1)) is None
    assert loader.get_service_price("unknown") is None


def test_nested_product_prices_keep_file_currency() -> None:
    loader = PricesLoader(Path("/tmp"), {})
    loader.load(
        {
            "prices": {
                "unit": {"currency": " eur "},
                "product_prices": [
                    {
                        "product_id": "example",
                        "zone": "domestic",
                        "weight_tier": "W0020",
                        "price": [{"amount": 10}],
                    }
                ],
            }
        }
    )
    assert loader.get_data()[0].currency == "EUR"
