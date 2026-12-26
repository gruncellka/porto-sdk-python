"""Service catalog dates."""

from __future__ import annotations

import json
from pathlib import Path

from porto_sdk.data.entities.services import ServicesLoader


def test_services_loader_reads_installed_catalog(porto_data_path: str) -> None:
    raw = json.loads(
        Path(porto_data_path)
        .joinpath("providers", "deutschepost", "services.json")
        .read_text(encoding="utf-8")
    )
    loader = ServicesLoader(Path(porto_data_path), {})
    loader.load({})
    assert loader.get_data() == []
    loader.load(raw)
    rows = loader.get_data()
    assert len(rows) == len(raw["services"])
    for item in raw["services"]:
        loaded = loader.get_service(item["id"])
        assert loaded is not None
        assert loaded.effective_from == item.get("effective_from")
        assert loaded.effective_to == item.get("effective_to")
    assert loader.get_service("missing") is None
    expected = {
        row.id
        for row in loader.get_data()
        if not row.product_ids or "standardbrief" in row.product_ids
    }
    assert {row.id for row in loader.get_services_for_product("standardbrief")} == expected
    world = {row.id for row in loader.get_services_for_zone("world")}
    assert "einschreiben" in world
    assert "einschreiben_einwurf" not in world
