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
                        {"length": {"min": 100}},
                        {
                            "zones": ["domestic"],
                            "effective_from": start,
                            "effective_to": next,
                            "length": {"min": 100, "max": 353},
                            "width": {"max": 250},
                            "thickness": {},
                            "weight": {"max": 500},
                            "length_ratio": 1.4,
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
    assert gross.format[0].length is not None and gross.format[0].length.min == 100
    period = gross.format[1]
    assert period.effective_to == next
    assert period.length is not None and period.length.min == 100
    assert period.width is not None and period.width.max == 250
    assert period.thickness is None
    assert period.weight is not None and period.weight.max == 500
    assert period.length_ratio == 1.4
    plain = loader.get_product("plain")
    assert plain is not None and plain.format == []
