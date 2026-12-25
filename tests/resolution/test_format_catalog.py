"""Dated format, catalog listing, match, and wire checks."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

from porto_sdk import PortoClient, PortoConfig
from porto_sdk.config import ProviderRuntimeConfig
from porto_sdk.services.execution_binding import ExecutionBinding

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


def _format_thickness(product: dict, zone: str, on: str) -> int | None:
    for period in product.get("format") or []:
        if zone not in (period.get("zones") or []):
            continue
        if not _live(period, on):
            continue
        thickness = period.get("thickness") or {}
        maximum = thickness.get("max")
        return int(maximum) if maximum is not None else None
    return None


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
    before_thickness = _format_thickness(products["grossbrief"], "domestic", close)
    after_thickness = _format_thickness(products["grossbrief"], "domestic", next)
    assert "grossbrief" in before and "grossbrief" in after
    if before_thickness is not None:
        assert before["grossbrief"].max_weight == 500
        assert before["grossbrief"].format is not None
        assert before["grossbrief"].format.thickness is not None
        assert before["grossbrief"].format.thickness.max == before_thickness
    if after_thickness is not None:
        assert after["grossbrief"].max_weight == 1000
        assert after["grossbrief"].format is not None
        assert after["grossbrief"].format.thickness is not None
        assert after["grossbrief"].format.thickness.max == after_thickness
    else:
        assert after["grossbrief"].max_weight == before["grossbrief"].max_weight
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
        row = [item for item in after_rows if item.id == "midibrief"][0]
        assert row.format is not None
        assert row.format.thickness is not None
        assert row.format.thickness.max == 20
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
    products = _products(porto_data_path)
    after_thickness = _format_thickness(products["grossbrief"], "domestic", next)
    try:
        resolved = bound.resolve(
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
        assert after_thickness is None
        assert resolved.product.id == "maxibrief"


def _assert_live_format(porto: object, expected: int | None) -> None:
    fmt = getattr(porto, "format", None)
    if expected is None:
        assert fmt is None or getattr(fmt, "thickness", None) is None
        return
    assert fmt is not None
    assert fmt.thickness is not None
    assert fmt.thickness.max == expected


def test_omitted_thickness_informs_live_bound(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    porto = bound.resolve(country_code="DE", weight=20)
    expected = _format_thickness(
        _products(porto_data_path)["standardbrief"],
        "domestic",
        date.today().isoformat(),
    )
    assert porto.product.id == "standardbrief"
    _assert_live_format(porto, expected)


def test_supplied_thickness_that_fits_keeps_standardbrief(porto_data_path: str) -> None:
    from porto_sdk.types import Dimensions

    bound = _provider(porto_data_path)
    expected = _format_thickness(
        _products(porto_data_path)["standardbrief"],
        "domestic",
        date.today().isoformat(),
    )
    porto = bound.resolve(
        country_code="DE",
        weight=20,
        dimensions=Dimensions(length=220, width=110, height=110, thickness=5),
    )
    assert porto.product.id == "standardbrief"
    _assert_live_format(porto, expected)


def test_supplied_thickness_miss_rejects_standardbrief(porto_data_path: str) -> None:
    from porto_sdk.types import Dimensions

    bound = _provider(porto_data_path)
    expected = _format_thickness(
        _products(porto_data_path)["standardbrief"],
        "domestic",
        date.today().isoformat(),
    )
    dims = Dimensions(length=220, width=110, height=110, thickness=6)
    if expected is None or 6 <= expected:
        porto = bound.resolve(country_code="DE", weight=20, dimensions=dims)
        assert porto.product.id == "standardbrief"
        return
    try:
        bound.resolve(country_code="DE", weight=20, dimensions=dims)
    except Exception as exc:
        assert getattr(exc, "code", None) == "PORTO_PRODUCT_NOT_FOUND"
    else:
        raise AssertionError("expected thickness miss to reject")
    try:
        bound.resolve(
            country_code="DE",
            weight=20,
            product_id="standardbrief",
            dimensions=dims,
        )
    except Exception as exc:
        assert getattr(exc, "code", None) == "PORTO_PRODUCT_NOT_FOUND"
    else:
        raise AssertionError("expected pinned thickness miss to reject")


def test_height_without_thickness_does_not_check_pack(porto_data_path: str) -> None:
    from porto_sdk.types import Dimensions

    bound = _provider(porto_data_path)
    expected = _format_thickness(
        _products(porto_data_path)["standardbrief"],
        "domestic",
        date.today().isoformat(),
    )
    porto = bound.resolve(
        country_code="DE",
        weight=20,
        dimensions=Dimensions(length=220, width=110, height=6),
    )
    assert porto.product.id == "standardbrief"
    _assert_live_format(porto, expected)


def test_swiss_thickness_surcharge_follows_rule_period(porto_data_path: str) -> None:
    from porto_sdk.types import Dimensions

    bound = _provider(porto_data_path, "swisspost")
    dims = Dimensions(length=220, width=110, height=25, thickness=25)
    live = datetime(2026, 6, 1, 12, tzinfo=UTC)
    swiss = _products(porto_data_path, "swisspost")["a_post_standardbrief"]
    live_max = _format_thickness(swiss, "domestic", "2026-06-01")
    next_max = _format_thickness(swiss, "domestic", next)
    omitted = bound.resolve(
        country_code="CH",
        weight=20,
        product_id="a_post_standardbrief",
        as_of=live,
    )
    _assert_live_format(omitted, live_max)
    assert "zuschlag_dicke" not in omitted.service_ids
    before = bound.resolve(
        country_code="CH",
        weight=20,
        product_id="a_post_standardbrief",
        dimensions=dims,
        as_of=live,
    )
    assert "zuschlag_dicke" in before.service_ids
    after_omitted = bound.resolve(
        country_code="CH",
        weight=20,
        product_id="a_post_standardbrief",
        as_of=next_at,
    )
    _assert_live_format(after_omitted, next_max)
    assert "zuschlag_dicke" not in after_omitted.service_ids
    try:
        after = bound.resolve(
            country_code="CH",
            weight=20,
            product_id="a_post_standardbrief",
            dimensions=dims,
            as_of=next_at,
        )
    except Exception as exc:
        assert next_max is not None and 25 > next_max
        assert getattr(exc, "code", None) == "PORTO_PRODUCT_NOT_FOUND"
    else:
        assert next_max is None or 25 <= next_max
        assert "zuschlag_dicke" in after.service_ids


def test_resolution_cache_includes_thickness(porto_data_path: str) -> None:
    from porto_sdk.types import Dimensions

    bound = _provider(porto_data_path, "swisspost")
    live = datetime(2026, 6, 1, 12, tzinfo=UTC)
    omitted = bound.resolve(
        country_code="CH",
        weight=20,
        product_id="a_post_standardbrief",
        as_of=live,
    )
    thick = bound.resolve(
        country_code="CH",
        weight=20,
        product_id="a_post_standardbrief",
        dimensions=Dimensions(length=220, width=110, height=25, thickness=25),
        as_of=live,
    )
    assert "zuschlag_dicke" not in omitted.service_ids
    assert "zuschlag_dicke" in thick.service_ids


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
