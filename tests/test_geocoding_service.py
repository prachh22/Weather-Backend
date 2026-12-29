"""Service-layer tests for app.services.geocoding.

Covers all four acceptance criteria for US-005:
  AC1 — correct parameters sent to upstream and results mapped for UI
  AC2 — empty/whitespace guard is at the route layer (tested in test_geocoding.py)
  AC3 — no shared mutable state between successive calls
  AC4 — API errors handled without crash
"""

from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.services.geocoding import _build_display_name, _map_result, search_locations
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _raw_location(**overrides) -> dict:
    base = {
        "id": 2643743,
        "name": "London",
        "admin1": "England",
        "country": "United Kingdom",
        "latitude": 51.50853,
        "longitude": -0.12574,
        "timezone": "Europe/London",
    }
    base.update(overrides)
    return base


def _make_http_response(payload: dict, status_code: int = 200) -> MagicMock:
    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = status_code
    mock_resp.json.return_value = payload
    mock_resp.raise_for_status = MagicMock()
    return mock_resp


def _make_http_error_response(status_code: int) -> MagicMock:
    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = status_code
    error = httpx.HTTPStatusError(
        message=f"HTTP {status_code}",
        request=MagicMock(),
        response=mock_resp,
    )
    mock_resp.raise_for_status = MagicMock(side_effect=error)
    return mock_resp


async def _call_search(payload: dict, *, name: str = "London", count: int = 5, language: str = "en"):
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.return_value = _make_http_response(payload)
    result = await search_locations(
        client=mock_client,
        base_url="https://geocoding-api.example.com",
        name=name,
        count=count,
        language=language,
    )
    return result, mock_client.get.call_args


# ---------------------------------------------------------------------------
# AC1 — _build_display_name
# ---------------------------------------------------------------------------


def test_display_name_all_parts_present():
    raw = {"name": "London", "admin1": "England", "country": "United Kingdom"}
    assert _build_display_name(raw) == "London, England, United Kingdom"


def test_display_name_name_only():
    raw = {"name": "London"}
    assert _build_display_name(raw) == "London"


def test_display_name_name_and_country_no_region():
    raw = {"name": "Tokyo", "country": "Japan"}
    assert _build_display_name(raw) == "Tokyo, Japan"


def test_display_name_name_and_region_no_country():
    raw = {"name": "Springfield", "admin1": "Illinois"}
    assert _build_display_name(raw) == "Springfield, Illinois"


def test_display_name_all_absent_returns_empty():
    assert _build_display_name({}) == ""


# ---------------------------------------------------------------------------
# AC1 — _map_result
# ---------------------------------------------------------------------------


def test_map_result_full_data():
    raw = _raw_location()
    loc = _map_result(raw)
    assert loc.id == 2643743
    assert loc.name == "London"
    assert loc.display_name == "London, England, United Kingdom"
    assert loc.region == "England"
    assert loc.country == "United Kingdom"
    assert loc.latitude == 51.50853
    assert loc.longitude == -0.12574
    assert loc.timezone == "Europe/London"


def test_map_result_optional_fields_absent():
    raw = {"id": 1, "name": "Noplace", "latitude": 10.0, "longitude": 20.0}
    loc = _map_result(raw)
    assert loc.id == 1
    assert loc.name == "Noplace"
    assert loc.region is None
    assert loc.country is None
    assert loc.timezone is None
    assert loc.display_name == "Noplace"


def test_map_result_missing_id_defaults_zero():
    raw = {"name": "X", "latitude": 1.0, "longitude": 2.0}
    loc = _map_result(raw)
    assert loc.id == 0


def test_map_result_missing_lat_lon_default_zero():
    raw = {"id": 5, "name": "X"}
    loc = _map_result(raw)
    assert loc.latitude == 0.0
    assert loc.longitude == 0.0


# ---------------------------------------------------------------------------
# AC1 — search_locations sends correct params to upstream
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_search_sends_correct_params():
    result, call_args = await _call_search(
        {"results": [_raw_location()]},
        name="Paris",
        count=5,
        language="en",
    )
    params = call_args.kwargs["params"]
    assert params["name"] == "Paris"
    assert params["count"] == 5
    assert params["language"] == "en"
    assert params["format"] == "json"


@pytest.mark.asyncio
async def test_search_maps_returned_results():
    payload = {"results": [_raw_location(), _raw_location(id=99, name="London City")]}
    result, _ = await _call_search(payload)
    assert len(result.results) == 2
    assert result.results[0].name == "London"
    assert result.results[1].name == "London City"


@pytest.mark.asyncio
async def test_search_respects_count_param():
    """Service passes count to upstream; upstream enforces the limit."""
    _, call_args = await _call_search({"results": []}, count=3)
    assert call_args.kwargs["params"]["count"] == 3


@pytest.mark.asyncio
async def test_search_empty_results_array():
    result, _ = await _call_search({"results": []})
    assert result.results == []


@pytest.mark.asyncio
async def test_search_null_results_does_not_crash():
    """AC1/AC4: upstream returning results: null must not crash."""
    result, _ = await _call_search({"results": None})
    assert result.results == []


@pytest.mark.asyncio
async def test_search_absent_results_key_does_not_crash():
    """AC1/AC4: upstream omitting the results key must not crash."""
    result, _ = await _call_search({})
    assert result.results == []


# ---------------------------------------------------------------------------
# AC3 — no shared mutable state between successive calls
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_successive_calls_are_independent():
    """AC3: each call returns its own results with no cross-contamination."""
    mock_client_a = AsyncMock(spec=httpx.AsyncClient)
    mock_client_a.get.return_value = _make_http_response(
        {"results": [_raw_location(id=1, name="London")]}
    )
    mock_client_b = AsyncMock(spec=httpx.AsyncClient)
    mock_client_b.get.return_value = _make_http_response(
        {"results": [_raw_location(id=2, name="Paris", admin1="Île-de-France", country="France")]}
    )

    result_a = await search_locations(
        client=mock_client_a, base_url="https://api.example.com", name="London", count=5, language="en"
    )
    result_b = await search_locations(
        client=mock_client_b, base_url="https://api.example.com", name="Paris", count=5, language="en"
    )

    assert result_a.results[0].name == "London"
    assert result_b.results[0].name == "Paris"
    # Confirm the two results share no identity
    assert result_a is not result_b
    assert result_a.results is not result_b.results


# ---------------------------------------------------------------------------
# AC4 — API errors handled without crash
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_timeout_raises_upstream_timeout_error():
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.side_effect = httpx.TimeoutException("timed out")
    with pytest.raises(UpstreamTimeoutError):
        await search_locations(
            client=mock_client,
            base_url="https://api.example.com",
            name="London",
            count=5,
            language="en",
        )


@pytest.mark.asyncio
async def test_connect_error_raises_upstream_network_error():
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.side_effect = httpx.ConnectError("refused")
    with pytest.raises(UpstreamNetworkError):
        await search_locations(
            client=mock_client,
            base_url="https://api.example.com",
            name="London",
            count=5,
            language="en",
        )


@pytest.mark.asyncio
async def test_http_500_raises_upstream_server_error():
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.return_value = _make_http_error_response(500)
    with pytest.raises(UpstreamServerError) as exc_info:
        await search_locations(
            client=mock_client,
            base_url="https://api.example.com",
            name="London",
            count=5,
            language="en",
        )
    assert exc_info.value.status_code == 500


@pytest.mark.asyncio
async def test_http_429_raises_upstream_server_error():
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.return_value = _make_http_error_response(429)
    with pytest.raises(UpstreamServerError) as exc_info:
        await search_locations(
            client=mock_client,
            base_url="https://api.example.com",
            name="London",
            count=5,
            language="en",
        )
    assert exc_info.value.status_code == 429
