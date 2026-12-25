"""Service catalog dates."""

from pathlib import Path

from porto_sdk.data.entities.services import ServicesLoader

start = "2026-01-01"
next = "2027-01-01"


def test_services_loader_keeps_optional_dates() -> None:
    loader = ServicesLoader(Path("/tmp"), {})
    loader.load(
        {
            "services": [
                {"id": "einschreiben", "kind": "registered"},
                {
                    "id": "einschreiben_einwurf",
                    "kind": "registered",
                    "effective_from": start,
                    "effective_to": next,
                    "product_ids": ["standardbrief"],
                    "supported_zones": ["domestic"],
                },
            ]
        }
    )
    rows = loader.get_data()
    assert len(rows) == 2
    plain = loader.get_service("einschreiben")
    dated = loader.get_service("einschreiben_einwurf")
    assert plain is not None and plain.effective_from is None
    assert dated is not None
    assert dated.effective_from == start
    assert dated.effective_to == next
    assert loader.get_service("missing") is None
    assert {row.id for row in loader.get_services_for_product("standardbrief")} == {
        "einschreiben",
        "einschreiben_einwurf",
    }
    assert {row.id for row in loader.get_services_for_zone("world")} == {"einschreiben"}
