from __future__ import annotations

import json
from pathlib import Path

from porto_sdk.data.graph_normalize import normalize_resolution_graph
from porto_sdk.data.loader import PortoDataLoader
from porto_sdk.services.mark_resolution import resolve_mark_profile_id


def _graph(path: str) -> dict:
    return json.loads(
        Path(path).joinpath("providers", "deutschepost", "graph.json").read_text(encoding="utf-8")
    )


def test_normalize_installed_graph(porto_data_path: str) -> None:
    raw = _graph(porto_data_path)
    graph = normalize_resolution_graph(raw)
    edges = raw["edges"]
    assert graph.links == edges["products"]
    assert graph.mark_edges == edges["marks"]
    assert graph.wire_edges == edges["wire"]
    assert graph.services == list(raw.get("services") or [])
    assert graph.strategy == raw.get("strategy")


def test_resolve_mark_profile_from_installed_graph(porto_data_path: str) -> None:
    loader = PortoDataLoader(porto_data_path, provider="deutschepost")
    mark_edges = loader.resolution_graph.mark_edges
    domestic = mark_edges["domestic"]
    assert (
        resolve_mark_profile_id(
            mark_edges=mark_edges,
            zone_id="domestic",
            service_ids=None,
            default_profile_id=domestic["profile"],
        )
        == domestic["profile"]
    )
    assert (
        resolve_mark_profile_id(
            mark_edges=mark_edges,
            zone_id="domestic",
            service_ids=["einschreiben"],
            default_profile_id=domestic["profile"],
        )
        == domestic["services"]["einschreiben"]
    )
