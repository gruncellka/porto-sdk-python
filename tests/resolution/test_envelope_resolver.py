# pyright: reportMissingImports=false
import pytest  # type: ignore[import-not-found]

from porto_sdk import PortoClient
from porto_sdk.config import PortoConfig, ProviderRuntimeConfig
from porto_sdk.data.loader import PortoDataLoader


def _client(porto_data_path: str) -> PortoClient:
    return PortoClient(
        PortoConfig(
            providers={"deutschepost": ProviderRuntimeConfig()},
            data=porto_data_path,
            strict_data_validation=False,
        )
    )


@pytest.mark.offline
@pytest.mark.asyncio
async def test_envelope_resolver_applies_format_policy(porto_data_path) -> None:
    result = await _client(porto_data_path).envelopes.identify(envelope_format="DL", weight=20)
    envelope = PortoDataLoader(porto_data_path, provider="deutschepost").get_envelope("DL")
    assert envelope is not None
    assert result.format == "DL"
    assert result.width == envelope.width
    assert result.height == envelope.height
    assert result.resolution_weight == 20


@pytest.mark.offline
@pytest.mark.asyncio
async def test_envelope_resolver_policy_formats_exist_in_loaded_dimensions(porto_data_path) -> None:
    client = _client(porto_data_path)
    loaded = {row.id for row in client.envelopes.list()}
    for envelope in PortoDataLoader(porto_data_path, provider="deutschepost").list_envelopes():
        assert envelope.id in loaded


@pytest.mark.offline
@pytest.mark.asyncio
async def test_envelope_resolver_supports_formats_loaded_from_porto_data(porto_data_path) -> None:
    envelope = PortoDataLoader(porto_data_path, provider="deutschepost").get_envelope("B4")
    assert envelope is not None
    result = await _client(porto_data_path).envelopes.identify(envelope_format="B4", weight=20)
    assert result.width == envelope.width
    assert result.height == envelope.height
