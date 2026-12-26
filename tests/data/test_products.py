"""Product catalog loading."""

from __future__ import annotations

import json
from pathlib import Path

from porto_sdk.data.entities.products import ProductsLoader


def test_products_loader_reads_installed_catalog(porto_data_path: str) -> None:
    raw = json.loads(
        Path(porto_data_path)
        .joinpath("providers", "deutschepost", "products.json")
        .read_text(encoding="utf-8")
    )
    loader = ProductsLoader(Path(porto_data_path), {})
    loader.load(raw)
    rows = loader.get_data()
    assert len(rows) == len(raw["products"])
    standard = loader.get_product("standardbrief")
    catalog = next(row for row in raw["products"] if row["id"] == "standardbrief")
    assert standard is not None
    assert standard.envelope_ids == list(catalog.get("envelope_ids") or [])
    assert loader.get_product("missing") is None
