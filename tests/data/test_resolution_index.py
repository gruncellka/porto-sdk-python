"""Tests for ResolutionIndex and service_prices loading."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from porto_sdk import PortoClient, PortoConfig
from porto_sdk.catalog_time import Period, pick
from porto_sdk.config import ProviderRuntimeConfig
from porto_sdk.data.loader import PortoDataLoader
from tests.support.bound_provider import bound_provider
from tests.support.porto_features_path import get_porto_data_path

ON = date(2026, 12, 31)


def _service_amount(service_id: str, zone: str | None = None) -> int:
    raw = json.loads(
        Path(get_porto_data_path())
        .joinpath("providers", "deutschepost", "prices", "services.json")
        .read_text(encoding="utf-8")
    )
    row = next(
        item
        for item in raw["service_prices"]
        if item["service_id"] == service_id and item.get("zone") == zone
    )
    periods = [
        Period(
            amount=int(item.get("amount", item.get("price", 0)) or 0),
            effective_from=item.get("effective_from"),
            effective_to=item.get("effective_to"),
        )
        for item in row["price"]
        if isinstance(item, dict)
    ]
    chosen = pick(periods, ON)
    assert chosen is not None
    return chosen.amount


@pytest.mark.offline
def test_resolution_index_de_standardbrief_domestic():
    loader = PortoDataLoader(
        get_porto_data_path(),
        provider="deutschepost",
        verify_checksums=False,
        strict_mode=False,
    )
    assert loader.resolution_index is not None
    ids = loader.resolution_index.candidates("domestic", "W0020")
    assert "standardbrief" in ids


@pytest.mark.offline
def test_service_prices_loaded_for_deutschepost():
    loader = PortoDataLoader(
        get_porto_data_path(),
        provider="deutschepost",
        verify_checksums=False,
        strict_mode=False,
    )
    loader.provider_date = ON
    assert loader.get_service_price("einschreiben") is None
    assert loader.get_service_price("einschreiben", "domestic") == _service_amount(
        "einschreiben", "domestic"
    )
    assert loader.get_service_price("einschreiben", "world") == _service_amount(
        "einschreiben", "world"
    )
    assert loader.get_service_price("einschreiben", "zone_1_eu") == _service_amount(
        "einschreiben", "zone_1_eu"
    )
    assert loader.get_service_price("einschreiben", "zone_2_europe") == _service_amount(
        "einschreiben", "zone_2_europe"
    )
    assert loader.get_service_price("einschreiben_einwurf") == _service_amount(
        "einschreiben_einwurf"
    )


@pytest.mark.offline
def test_resolver_reads_catalog_einschreiben_by_zone():
    client = PortoClient(
        PortoConfig(
            providers={"deutschepost": ProviderRuntimeConfig()},
            data=get_porto_data_path(),
            strict_data_validation=False,
        )
    )
    resolver = bound_provider(client)._resolver
    resolver.data_loader.provider_date = ON
    assert resolver.get_service_price("einschreiben") is None
    assert resolver.get_service_price("einschreiben", "domestic") == _service_amount(
        "einschreiben", "domestic"
    )
    assert resolver.get_service_price("einschreiben", "world") == _service_amount(
        "einschreiben", "world"
    )
    assert resolver.get_service_price("einschreiben", "zone_1_eu") == _service_amount(
        "einschreiben", "zone_1_eu"
    )
    assert resolver.get_service_price("einschreiben", "zone_2_europe") == _service_amount(
        "einschreiben", "zone_2_europe"
    )
    assert resolver.get_service_price("einschreiben_einwurf") == _service_amount(
        "einschreiben_einwurf"
    )


@pytest.mark.offline
def test_resolution_index_build_from_graph():
    loader = PortoDataLoader(
        get_porto_data_path(),
        provider="laposte",
        verify_checksums=False,
        strict_mode=False,
    )
    index = loader.resolution_index
    assert index is not None
    assert index.has_graph_edge("lettre_verte")


@pytest.mark.offline
def test_price_overweight_is_too_heavy():
    from porto_sdk.errors import PortoError, PortoErrorCode

    client = PortoClient(
        PortoConfig(
            providers={"deutschepost": ProviderRuntimeConfig()},
            data=get_porto_data_path(),
            strict_data_validation=False,
        )
    )
    with pytest.raises(PortoError) as exc:
        bound_provider(client).price(
            product_id="standardbrief",
            country_code="DE",
            weight=50000,
        )
    assert exc.value.code == PortoErrorCode.PORTO_TOO_HEAVY
