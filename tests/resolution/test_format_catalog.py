"""Dated format, catalog listing, match, and wire checks."""

from datetime import UTC, datetime

from porto_sdk import PortoClient, PortoConfig
from porto_sdk.config import ProviderRuntimeConfig
from porto_sdk.services.execution_binding import ExecutionBinding


def _provider(porto_data_path: str, provider: str = "deutschepost"):
    client = PortoClient(
        PortoConfig(
            data=porto_data_path,
            providers={provider: ProviderRuntimeConfig()},
        )
    )
    return client.provider(provider)


def test_options_max_weight_follows_format_period(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    before = {
        row.id: row
        for row in bound.options(
            country_code="DE",
            weight=500,
            as_of=datetime(2026, 12, 31, 12, tzinfo=UTC),
        )
    }
    after = {
        row.id: row
        for row in bound.options(
            country_code="DE",
            weight=500,
            as_of=datetime(2027, 1, 1, 12, tzinfo=UTC),
        )
    }
    assert before["grossbrief"].max_weight == 500
    assert after["grossbrief"].max_weight == 1000
    assert before["grossbrief"].format is not None
    assert before["grossbrief"].format.weight is not None
    assert before["grossbrief"].format.weight.max == 500
    world_before = {
        row.id
        for row in bound.options(
            country_code="FR",
            weight=100,
            as_of=datetime(2026, 12, 31, 12, tzinfo=UTC),
        )
    }
    world_after = {
        row.id
        for row in bound.options(
            country_code="FR",
            weight=100,
            as_of=datetime(2027, 1, 1, 12, tzinfo=UTC),
        )
    }
    assert "midibrief" not in world_before
    assert "midibrief" in world_after


def test_products_lists_without_weight_ladder(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    before = {
        row.id
        for row in bound.products(as_of=datetime(2026, 12, 31, 12, tzinfo=UTC))
    }
    after = {
        row.id
        for row in bound.products(
            country_code="FR",
            as_of=datetime(2027, 1, 1, 12, tzinfo=UTC),
        )
    }
    assert "midibrief" not in before
    assert "grossbrief" in before
    assert "midibrief" in after
    midi = next(row for row in bound.products(
        country_code="FR",
        as_of=datetime(2027, 1, 1, 12, tzinfo=UTC),
    ) if row.id == "midibrief")
    assert midi.format is not None
    assert midi.format.length is not None
    assert midi.format.length.max == 381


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


def test_domestic_501g_is_ambiguous_after_2027(porto_data_path: str) -> None:
    bound = _provider(porto_data_path)
    try:
        bound.resolve(
            country_code="DE",
            weight=501,
            as_of=datetime(2027, 1, 1, 12, tzinfo=UTC),
        )
    except Exception as exc:
        assert getattr(exc, "code", None) == "PORTO_PRODUCT_AMBIGUOUS"
        details = getattr(exc, "details", {}) or {}
        ids = {row.get("product_id") for row in details.get("candidates") or []}
        assert "grossbrief" in ids
        assert "maxibrief" in ids
    else:
        raise AssertionError("expected PORTO_PRODUCT_AMBIGUOUS")


def test_swiss_thickness_surcharge_follows_rule_period(porto_data_path: str) -> None:
    from porto_sdk.types import Dimensions

    bound = _provider(porto_data_path, "swisspost")
    dims = Dimensions(length=220, width=110, height=25, thickness=25)
    before = bound.resolve(
        country_code="CH",
        weight=20,
        product_id="a_post_standardbrief",
        dimensions=dims,
        as_of=datetime(2026, 6, 1, 12, tzinfo=UTC),
    )
    assert "zuschlag_dicke" in before.service_ids
    try:
        bound.resolve(
            country_code="CH",
            weight=20,
            product_id="a_post_standardbrief",
            dimensions=dims,
            as_of=datetime(2027, 1, 1, 12, tzinfo=UTC),
        )
    except Exception as exc:
        assert getattr(exc, "code", None) is not None
    else:
        raise AssertionError("expected 25 mm to leave the 2027 format")


def test_wire_codes_follow_provider_date(porto_data_path: str) -> None:
    from porto_sdk.data.loader import PortoDataLoader

    loader = PortoDataLoader(porto_data_path, provider="deutschepost")
    binding = ExecutionBinding(loader)
    loader.provider_date = datetime(2026, 12, 31, tzinfo=UTC).date()
    assert (
        binding.resolve_wire_code(
            wire="internetmarke", product_id="grossbrief", zone_id="world"
        )
        == 10051
    )
    loader.provider_date = datetime(2027, 1, 1, tzinfo=UTC).date()
    assert (
        binding.resolve_wire_code(
            wire="internetmarke", product_id="grossbrief", zone_id="world"
        )
        == 10071
    )
    assert (
        binding.resolve_wire_code(
            wire="internetmarke", product_id="midibrief", zone_id="world"
        )
        == 10051
    )
