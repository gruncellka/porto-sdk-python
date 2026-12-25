"""Dated catalog listing, match, and wire checks."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from porto_sdk import PortoClient, PortoConfig
from porto_sdk.config import ProviderRuntimeConfig
from porto_sdk.services.execution_binding import ExecutionBinding
from porto_sdk.types import Dimensions

close = "2026-12-31"
next = "2027-01-01"
close_at = datetime.fromisoformat(f"{close}T12:00:00+00:00")
next_at = datetime.fromisoformat(f"{next}T12:00:00+00:00")


def _provider(porto_data_path: str, provider: str = "deutschepost"):
    client = PortoClient(
        PortoConfig(
            data=porto_data_path,
            providers={provider: ProviderRuntimeConfig()},
        )
    )
    return client.provider(provider)


def _json(path: str, *parts: str) -> dict:
    return json.loads(Path(path).joinpath(*parts).read_text(encoding="utf-8"))


def _products(path: str, provider: str = "deutschepost") -> dict[str, dict]:
    rows = _json(path, "providers", provider, "products.json").get("products") or []
    return {row["id"]: row for row in rows}


def _live(period: dict, on: str) -> bool:
    start = period.get("effective_from")
    end = period.get("effective_to")
    if start and on < start:
        return False
    return not (end and on >= end)


def _wire_base(path: str, product_id: str, zone_id: str, on: str):
    graph = _json(path, "providers", "deutschepost", "graph.json")
    edges = graph.get("edges") or graph
    wire = ((edges.get("wire") or {}).get("internetmarke") or {}).get(product_id) or {}
    raw = (wire.get(zone_id) or {}).get("base")
    if not isinstance(raw, list):
        return raw
    for period in raw:
        if _live(period, on):
            return period.get("code")
    return None


def test_options_max_weight_follows_live_price_tiers(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    before = {
        row.id: row
        for row in bound.options(
            country_code="DE",
            weight=500,
            as_of=close_at,
        )
    }
    after = {
        row.id: row
        for row in bound.options(
            country_code="DE",
            weight=500,
            as_of=next_at,
        )
    }
    products = _products(porto_data_path)
    assert "grossbrief" in before and "grossbrief" in after
    if after["grossbrief"].max_weight != before["grossbrief"].max_weight:
        assert before["grossbrief"].max_weight == 500
        assert after["grossbrief"].max_weight == 1000
    world_before = {
        row.id
        for row in bound.options(
            country_code="FR",
            weight=100,
            as_of=close_at,
        )
    }
    world_after = {
        row.id
        for row in bound.options(
            country_code="FR",
            weight=100,
            as_of=next_at,
        )
    }
    midi = products.get("midibrief")
    if midi and _live(midi, next) and not _live(midi, close):
        assert "midibrief" not in world_before
        assert "midibrief" in world_after
    else:
        assert "midibrief" not in world_before
        assert "midibrief" not in world_after


def test_products_lists_without_weight_ladder(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    before = {row.id for row in bound.products(as_of=close_at)}
    after_rows = bound.products(
        country_code="FR",
        as_of=next_at,
    )
    after = {row.id for row in after_rows}
    products = _products(porto_data_path)
    assert "grossbrief" in before
    midi = products.get("midibrief")
    if midi and _live(midi, next) and not _live(midi, close):
        assert "midibrief" not in before
        assert "midibrief" in after
    else:
        assert "midibrief" not in before
        assert "midibrief" not in after


def test_omitted_as_of_still_prices_today(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    rows = bound.options(country_code="DE", weight=20)
    assert any(row.id == "standardbrief" for row in rows)


def test_envelope_match_is_public(porto_data_path: str) -> None:
    client = PortoClient(
        PortoConfig(
            data=porto_data_path,
            providers={"deutschepost": ProviderRuntimeConfig()},
            strict_data_validation=False,
        )
    )
    match = client.envelopes.match("C5", "grossbrief")
    assert match.kind == "strict_match"


def test_domestic_501g_is_ambiguous_on_next_day(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    try:
        bound.resolve(
            country_code="DE",
            weight=501,
            as_of=next_at,
        )
    except Exception as exc:
        assert getattr(exc, "code", None) == "PORTO_PRODUCT_AMBIGUOUS"
        details = getattr(exc, "details", {}) or {}
        ids = {row.get("product_id") for row in details.get("candidates") or []}
        assert "grossbrief" in ids
        assert "maxibrief" in ids
    else:
        raise AssertionError("expected 501 g on the successor day to stay ambiguous")


def test_supplied_thickness_does_not_change_resolve(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    omitted = bound.resolve(country_code="DE", weight=20)
    supplied = bound.resolve(
        country_code="DE",
        weight=20,
        dimensions=Dimensions(length=220, width=110, height=110, thickness=25),
    )
    assert omitted.product.id == "standardbrief"
    assert supplied.product.id == "standardbrief"
    swiss = _provider(porto_data_path, "swisspost")
    swiss_porto = swiss.resolve(
        country_code="CH",
        weight=20,
        product_id="a_post_standardbrief",
        dimensions=Dimensions(length=220, width=110, height=25, thickness=25),
        as_of=datetime.fromisoformat("2026-06-01T12:00:00+00:00"),
    )
    assert swiss_porto.product.id == "a_post_standardbrief"
    assert swiss_porto.service_ids == ()


def test_wire_codes_follow_provider_date(porto_data_path: str) -> None:
    from porto_sdk.data.loader import PortoDataLoader

    loader = PortoDataLoader(porto_data_path, provider="deutschepost")
    binding = ExecutionBinding(loader)
    loader.provider_date = date.fromisoformat(close)
    before = binding.resolve_wire_code(
        wire="internetmarke", product_id="grossbrief", zone_id="world"
    )
    loader.provider_date = date.fromisoformat(next)
    after = binding.resolve_wire_code(
        wire="internetmarke", product_id="grossbrief", zone_id="world"
    )
    assert before == _wire_base(porto_data_path, "grossbrief", "world", close)
    assert after == _wire_base(porto_data_path, "grossbrief", "world", next)
    products = _products(porto_data_path)
    if "midibrief" in products:
        midi = binding.resolve_wire_code(
            wire="internetmarke", product_id="midibrief", zone_id="world"
        )
        assert midi == _wire_base(porto_data_path, "midibrief", "world", next)
