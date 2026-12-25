"""Product format period loading."""

from pathlib import Path

from porto_sdk.data.entities.products import ProductsLoader

start = "2026-01-01"
next = "2027-01-01"


def test_products_loader_reads_format_periods() -> None:
    loader = ProductsLoader(Path("/tmp"), {})
    loader.load(
        {
            "products": [
                {
                    "id": "grossbrief",
                    "name": "Grossbrief",
                    "zones": ["domestic"],
                    "format": [
                        "skip",
                        {"thickness": {"min": 1}},
                        {
                            "zones": ["domestic"],
                            "effective_from": start,
                            "effective_to": next,
                            "thickness": {"max": 20},
                        },
                    ],
                },
                {"id": "plain", "name": "Plain", "format": None},
            ]
        }
    )
    rows = loader.get_data()
    assert len(rows) == 2
    gross = loader.get_product("grossbrief")
    assert gross is not None
    assert len(gross.format) == 2
    assert gross.format[0].zones == []
    assert gross.format[0].thickness is not None and gross.format[0].thickness.min == 1
    period = gross.format[1]
    assert period.effective_to == next
    assert period.thickness is not None and period.thickness.max == 20
    plain = loader.get_product("plain")
    assert plain is not None and plain.format == []
