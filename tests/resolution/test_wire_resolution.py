"""Tests for graph.edges.wire resolution across providers."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from porto_sdk.config import CacheConfig
from porto_sdk.data.context import PostalResolutionContext
from porto_sdk.data.domain_validator import DomainIds
from porto_sdk.data.loader import PortoDataLoader
from porto_sdk.services.execution_binding import ExecutionBinding
from porto_sdk.services.porto_resolver import PortoResolver
from porto_sdk.services.wire_resolution import resolve_wire_code

close = date(2026, 12, 31)


def _resolver(porto_data_path: str, provider: str) -> PortoResolver:
    loader = PortoDataLoader(porto_data_path, provider=provider)
    validator = DomainIds(loader)
    ctx = PostalResolutionContext(loader=loader, provider_id=provider)
    return PortoResolver(ctx, validator, CacheConfig(enabled=False))


def _json(path: str, provider: str) -> dict:
    return json.loads(
        Path(path).joinpath("providers", provider, "graph.json").read_text(encoding="utf-8")
    )


def _live(raw, on: date):
    if not isinstance(raw, list):
        return raw
    for period in raw:
        start = period.get("effective_from")
        end = period.get("effective_to")
        if start and on.isoformat() < start:
            continue
        if end and on.isoformat() >= end:
            continue
        return period.get("code")
    return None


def _catalog_code(
    path: str,
    provider: str,
    wire: str,
    product_id: str,
    zone_id: str,
    service_id: str | None = None,
    on: date = close,
):
    graph = _json(path, provider)
    edges = graph.get("edges") or graph
    entry = (((edges.get("wire") or {}).get(wire) or {}).get(product_id) or {}).get(zone_id) or {}
    raw = (entry.get("services") or {}).get(service_id) if service_id else entry.get("base")
    if service_id and raw is None:
        raw = entry.get("base")
    return _live(raw, on)


class TestWireResolutionDeutschePost:
    def test_base_code_domestic(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="deutschepost")
        graph = loader.resolution_graph
        assert graph.strategy == "service"
        code = resolve_wire_code(
            wire_edges=graph.wire_edges,
            strategy=graph.strategy,
            wire="internetmarke",
            product_id="standardbrief",
            zone_id="domestic",
            on=close,
        )
        assert code == _catalog_code(
            porto_data_path, "deutschepost", "internetmarke", "standardbrief", "domestic"
        )

    def test_service_einschreiben(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="deutschepost")
        graph = loader.resolution_graph
        code = resolve_wire_code(
            wire_edges=graph.wire_edges,
            strategy=graph.strategy,
            wire="internetmarke",
            product_id="standardbrief",
            zone_id="domestic",
            service_ids=["einschreiben"],
            on=close,
        )
        assert code == _catalog_code(
            porto_data_path,
            "deutschepost",
            "internetmarke",
            "standardbrief",
            "domestic",
            "einschreiben",
        )

    def test_execution_binding_resolve_wire_code(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="deutschepost")
        loader.provider_date = close
        binding = ExecutionBinding(loader)
        code = binding.resolve_wire_code(
            wire="internetmarke",
            product_id="kompaktbrief",
            zone_id="zone_1_eu",
            service_ids=["einschreiben"],
        )
        assert code == _catalog_code(
            porto_data_path,
            "deutschepost",
            "internetmarke",
            "kompaktbrief",
            "zone_1_eu",
            "einschreiben",
        )


class TestWireResolutionUkrposhta:
    def test_string_base_code(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="ukrposhta")
        graph = loader.resolution_graph
        assert graph.strategy == "min"
        code = resolve_wire_code(
            wire_edges=graph.wire_edges,
            strategy=graph.strategy,
            wire="ukrposhta_ecom",
            product_id="lyst_standartnyi",
            zone_id="domestic",
            on=close,
        )
        assert code == _catalog_code(
            porto_data_path, "ukrposhta", "ukrposhta_ecom", "lyst_standartnyi", "domestic"
        )


class TestWireResolutionLaPoste:
    def test_strategy_id(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="laposte")
        graph = loader.resolution_graph
        assert graph.strategy == "id"

    def test_wire_base_equals_product_id(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="laposte")
        graph = loader.resolution_graph
        wire = graph.wire_edges["mon_timbre_en_ligne"]
        for product_id, zones in wire.items():
            for zone_id, entry in zones.items():
                assert entry["base"] == product_id, (
                    f"wire base must equal products.id for strategy id: {product_id}/{zone_id}"
                )

    def test_all_purchasable_products_wired(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="laposte")
        graph = loader.resolution_graph
        product_ids = {p.id for p in loader.get_all_products()}
        graph_ids = set(graph.links.keys())
        wire_ids = set(graph.wire_edges["mon_timbre_en_ligne"].keys())
        assert product_ids == graph_ids
        assert product_ids == wire_ids

    def test_resolve_lettre_recommandee_r_un(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="laposte")
        graph = loader.resolution_graph
        code = resolve_wire_code(
            wire_edges=graph.wire_edges,
            strategy=graph.strategy,
            wire="mon_timbre_en_ligne",
            product_id="lettre_recommandee_r_un",
            zone_id="domestic",
            on=close,
        )
        assert code == _catalog_code(
            porto_data_path,
            "laposte",
            "mon_timbre_en_ligne",
            "lettre_recommandee_r_un",
            "domestic",
        )


class TestPortoResolverWireApi:
    def test_list_wire_ids_deutschepost(self, porto_data_path):
        resolver = _resolver(porto_data_path, "deutschepost")
        assert resolver.list_wire_ids() == ["internetmarke"]

    def test_resolve_wire_code_via_execution_binding(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="deutschepost")
        loader.provider_date = close
        binding = ExecutionBinding(loader)
        code = binding.resolve_wire_code(
            wire="internetmarke",
            product_id="standardbrief",
            zone_id="domestic",
            service_ids=["einschreiben"],
        )
        assert code == _catalog_code(
            porto_data_path,
            "deutschepost",
            "internetmarke",
            "standardbrief",
            "domestic",
            "einschreiben",
        )


class TestWireResolutionSwissPost:
    def test_catalog_key_base(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="swisspost")
        graph = loader.resolution_graph
        code = resolve_wire_code(
            wire_edges=graph.wire_edges,
            strategy=graph.strategy,
            wire="webstamp",
            product_id="a_post_standardbrief",
            zone_id="domestic",
            on=close,
        )
        assert code == _catalog_code(
            porto_data_path, "swisspost", "webstamp", "a_post_standardbrief", "domestic"
        )

    def test_graph_loads_webstamp_wire(self, porto_data_path):
        loader = PortoDataLoader(porto_data_path, provider="swisspost")
        graph = loader.resolution_graph
        assert graph.strategy == "speed"
        assert "webstamp" in graph.wire_edges


def test_wire_on_rejects_unknown_base_shape(porto_data_path) -> None:
    from porto_sdk.services.wire_resolution import _wire_on

    assert _wire_on({"code": 9}, None) is None
    assert _wire_on(None, None) is None
    assert (
        _wire_on(
            [{"code": 9, "effective_from": "2027-01-01"}],
            close,
        )
        is None
    )
    loader = PortoDataLoader(porto_data_path, provider="deutschepost")
    edges = loader.resolution_graph.wire_edges
    try:
        resolve_wire_code(
            wire_edges={"internetmarke": {"example": {"world": {"base": {"code": 9}}}}},
            strategy=None,
            wire="internetmarke",
            product_id="example",
            zone_id="world",
        )
    except Exception as exc:
        assert getattr(exc, "code", None) == "PORTO_PRODUCT_NOT_FOUND"
    else:
        raise AssertionError("unknown wire base must fail")
    for kwargs in (
        {"wire": "missing", "product_id": "grossbrief", "zone_id": "world"},
        {"wire": "internetmarke", "product_id": "missing", "zone_id": "world"},
        {"wire": "internetmarke", "product_id": "grossbrief", "zone_id": "missing"},
    ):
        try:
            resolve_wire_code(wire_edges=edges, strategy=None, **kwargs)
        except Exception as exc:
            assert getattr(exc, "code", None) == "PORTO_PRODUCT_NOT_FOUND"
        else:
            raise AssertionError("missing wire edge must fail")
