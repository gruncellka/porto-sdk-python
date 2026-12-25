"""Price period loading and provider-date selection."""

from datetime import date
from pathlib import Path

from porto_sdk.data.entities.prices import PricesLoader

close = "2026-12-31"
next = "2027-01-01"
start = "2026-01-01"


def _loader() -> PricesLoader:
    return PricesLoader(Path("/tmp"), {})


def test_prices_loader_selects_periods_and_skips_bad_rows() -> None:
    loader = _loader()
    loader.load(
        {
            "product_prices": [
                {
                    "product_id": "standardbrief",
                    "zone": "domestic",
                    "weight_tier": "W0020",
                    "price": [
                        "skip",
                        {
                            "amount": 95,
                            "effective_from": start,
                            "effective_to": next,
                        },
                        {"price": 115, "effective_from": next},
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
                        "service_id": "einschreiben",
                        "zone": "domestic",
                        "price": [{"amount": 265, "effective_from": start}],
                    },
                ]
            },
        }
    )
    loader.load_service_prices(
        {
            "service_prices": [
                {
                    "service_id": "rueckschein",
                    "price": [{"amount": 200, "effective_from": start}],
                }
            ]
        }
    )

    assert len(loader.get_data()) == 2
    assert loader.get_prices_for_product("standardbrief")[0].price == 95
    assert loader.get_prices_for_zone("domestic")
    assert loader.get_pricing("standardbrief", "domestic", "W0020") is not None
    assert loader.get_pricing("standardbrief", "domestic", "W0020").price == 95
    assert loader.get_pricing("missing", "domestic", "W0020") is None
    assert (
        loader.get_pricing(
            "standardbrief", "domestic", "W0020", date.fromisoformat(close)
        ).price
        == 95
    )
    assert (
        loader.get_pricing(
            "standardbrief", "domestic", "W0020", date.fromisoformat(next)
        ).price
        == 115
    )
    assert loader.get_pricing("standardbrief", "domestic", "W0020", date(2025, 1, 1)) is None
    assert loader.get_pricing("blank", "domestic", "W0020").price == 0
    assert loader.get_service_price("einschreiben") is None
    assert loader.get_service_price("einschreiben", "domestic") == 265
    assert loader.get_service_price("einschreiben", "world") is None
    assert loader.get_service_price("rueckschein") == 200
    assert loader.get_service_price("rueckschein", None, date(2026, 6, 1)) == 200
    assert loader.get_service_price("rueckschein", None, date(2025, 1, 1)) is None
    assert loader.get_service_price("unknown") is None


def test_nested_product_prices_keep_file_currency() -> None:
    loader = _loader()
    loader.load(
        {
            "prices": {
                "unit": {"currency": " eur "},
                "product_prices": [
                    {
                        "product_id": "standardbrief",
                        "zone": "domestic",
                        "weight_tier": "W0020",
                        "price": [{"amount": 95}],
                    }
                ],
            }
        }
    )
    assert loader.get_data()[0].currency == "EUR"
