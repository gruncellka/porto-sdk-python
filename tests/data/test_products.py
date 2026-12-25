"""Product catalog loading."""

from pathlib import Path

from porto_sdk.data.entities.products import ProductsLoader


def test_products_loader_reads_catalog_rows() -> None:
    loader = ProductsLoader(Path("/tmp"), {})
    loader.load(
        {
            "products": [
                {
                    "id": "grossbrief",
                    "name": "Grossbrief",
                    "zones": ["domestic"],
                    "envelope_ids": ["C5"],
                },
                {"id": "plain", "name": "Plain"},
            ]
        }
    )
    rows = loader.get_data()
    assert len(rows) == 2
    gross = loader.get_product("grossbrief")
    assert gross is not None
    assert gross.envelope_ids == ["C5"]
    plain = loader.get_product("plain")
    assert plain is not None
