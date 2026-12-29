"""US-009: Service module handles request parameter construction and cancellation.

AC1 — Parameters built correctly per user input and settings:
  Exhaustive field-level assertions for every geocoding and forecast parameter
  required by the Open-Meteo integration spec.

AC2 — Older in-flight requests are cancelled or ignored:
  run_with_disconnect_guard cancels the upstream task when the client
  disconnects; CancelledError propagates cleanly through service functions.

AC3 — No data flicker or stale results after cancellation:
  Successive independent service calls produce fully independent response
  objects with no shared mutable state.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.api.v1.routes._guards import run_with_disconnect_guard
from app.services.geocoding import search_locations
from app.services.weather import fetch_forecast
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _make_response(payload: dict, status_code: int = 200) -> MagicMock:
    mock = MagicMock(spec=httpx.Response)
    mock.status_code = status_code
    mock.json.return_value = payload
    mock.raise_for_status = MagicMock()
    return mock


def _geo_payload(*ids: int) -> dict:
    return {
        "results": [
            {
                "id": i,
                "name": f"Place{i}",
                "admin1": "Region",
                "country": "Country",
                "latitude": float(i),
                "longitude": float(i),
                "timezone": "UTC",
            }
            for i in ids
        ]
    }


def _forecast_payload() -> dict:
    return {
        "current": {
            "time": "2024-06-01T12:00",
            "temperature_2m": 20.0,
            "apparent_temperature": 19.0,
            "relative_humidity_2m": 60,
            "wind_speed_10m": 10.0,
            "precipitation": 0.0,
            "weather_code": 1,
            "is_day": 1,
        },
        "daily": {
            "time": ["2024-06-01"],
            "weather_code": [1],
            "temperature_2m_max": [22.0],
            "temperature_2m_min": [14.0],
            "precipitation_sum": [0.0],
        },
        "hourly": {
            "time": ["2024-06-01T00:00"],
            "temperature_2m": [15.0],
            "weather_code": [0],
            "precipitation_probability": [5],
            "precipitation": [0.0],
            "wind_speed_10m": [10.0],
            "is_day": [0],
        },
    }


# ---------------------------------------------------------------------------
# AC1 — Geocoding: exhaustive parameter check
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_geocoding_params_name():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_geo_payload(1))
    await search_locations(client=client, base_url="https://geo.example.com", name="Berlin", count=5, language="en")
    params = client.get.call_args.kwargs["params"]
    assert params["name"] == "Berlin"


@pytest.mark.asyncio
async def test_geocoding_params_count():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_geo_payload(1))
    await search_locations(client=client, base_url="https://geo.example.com", name="X", count=5, language="en")
    assert client.get.call_args.kwargs["params"]["count"] == 5


@pytest.mark.asyncio
async def test_geocoding_params_language():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_geo_payload(1))
    await search_locations(client=client, base_url="https://geo.example.com", name="X", count=5, language="en")
    assert client.get.call_args.kwargs["params"]["language"] == "en"


@pytest.mark.asyncio
async def test_geocoding_params_format_json():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_geo_payload(1))
    await search_locations(client=client, base_url="https://geo.example.com", name="X", count=5, language="en")
    assert client.get.call_args.kwargs["params"]["format"] == "json"


@pytest.mark.asyncio
async def test_geocoding_params_all_four_present():
    """All four required parameters are sent in a single call."""
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_geo_payload(1))
    await search_locations(client=client, base_url="https://geo.example.com", name="Tokyo", count=5, language="en")
    params = client.get.call_args.kwargs["params"]
    for key in ("name", "count", "language", "format"):
        assert key in params, f"Missing geocoding param: {key}"


# ---------------------------------------------------------------------------
# AC1 — Forecast current fields: exhaustive check
# ---------------------------------------------------------------------------

_REQUIRED_CURRENT_FIELDS = [
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "is_day",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
]

_REQUIRED_HOURLY_FIELDS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation_probability",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
]

_REQUIRED_DAILY_FIELDS = [
    "weather_code",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
]


async def _fetch(client, **kwargs):
    defaults = dict(
        base_url="https://api.example.com",
        latitude=51.5,
        longitude=-0.1,
        timezone="auto",
        temperature_unit="celsius",
        wind_speed_unit="kmh",
        forecast_days=7,
    )
    defaults.update(kwargs)
    return await fetch_forecast(client=client, **defaults)


@pytest.mark.asyncio
@pytest.mark.parametrize("field", _REQUIRED_CURRENT_FIELDS)
async def test_forecast_current_field_present(field):
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client)
    current_param = client.get.call_args.kwargs["params"]["current"]
    assert field in current_param, f"Missing current field: {field}"


@pytest.mark.asyncio
@pytest.mark.parametrize("field", _REQUIRED_HOURLY_FIELDS)
async def test_forecast_hourly_field_present(field):
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client)
    hourly_param = client.get.call_args.kwargs["params"]["hourly"]
    assert field in hourly_param, f"Missing hourly field: {field}"


@pytest.mark.asyncio
@pytest.mark.parametrize("field", _REQUIRED_DAILY_FIELDS)
async def test_forecast_daily_field_present(field):
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client)
    daily_param = client.get.call_args.kwargs["params"]["daily"]
    assert field in daily_param, f"Missing daily field: {field}"


@pytest.mark.asyncio
async def test_forecast_params_forecast_days_default_7():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client, forecast_days=7)
    assert client.get.call_args.kwargs["params"]["forecast_days"] == 7


@pytest.mark.asyncio
async def test_forecast_params_timezone_auto():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client, timezone="auto")
    assert client.get.call_args.kwargs["params"]["timezone"] == "auto"


@pytest.mark.asyncio
async def test_forecast_params_timezone_explicit():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client, timezone="America/Chicago")
    assert client.get.call_args.kwargs["params"]["timezone"] == "America/Chicago"


@pytest.mark.asyncio
async def test_forecast_params_temperature_unit_celsius():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client, temperature_unit="celsius")
    assert client.get.call_args.kwargs["params"]["temperature_unit"] == "celsius"


@pytest.mark.asyncio
async def test_forecast_params_temperature_unit_fahrenheit():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client, temperature_unit="fahrenheit")
    assert client.get.call_args.kwargs["params"]["temperature_unit"] == "fahrenheit"


@pytest.mark.asyncio
async def test_forecast_params_wind_speed_unit_kmh():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client, wind_speed_unit="kmh")
    assert client.get.call_args.kwargs["params"]["wind_speed_unit"] == "kmh"


@pytest.mark.asyncio
async def test_forecast_params_wind_speed_unit_mph():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client, wind_speed_unit="mph")
    assert client.get.call_args.kwargs["params"]["wind_speed_unit"] == "mph"


@pytest.mark.asyncio
async def test_forecast_params_coordinates_passed_through():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = _make_response(_forecast_payload())
    await _fetch(client, latitude=48.85, longitude=2.35)
    params = client.get.call_args.kwargs["params"]
    assert params["latitude"] == 48.85
    assert params["longitude"] == 2.35


# ---------------------------------------------------------------------------
# AC2 — Disconnect guard: upstream task cancelled on client disconnect
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_guard_cancels_upstream_when_client_disconnects():
    """Guard cancels the upstream coroutine when is_disconnected() returns True."""
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def slow_upstream():
        started.set()
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled.set()
            raise
        return "result"

    mock_request = MagicMock()
    mock_request.is_disconnected = AsyncMock(side_effect=[False, True])

    with pytest.raises(Exception) as exc_info:
        await run_with_disconnect_guard(mock_request, slow_upstream())

    assert exc_info.value.status_code == 499
    assert cancelled.is_set()


@pytest.mark.asyncio
async def test_guard_returns_result_when_upstream_completes_first():
    """Guard returns the upstream result when it finishes before disconnect."""

    async def fast_upstream():
        return "data"

    mock_request = MagicMock()
    mock_request.is_disconnected = AsyncMock(return_value=False)

    result = await run_with_disconnect_guard(mock_request, fast_upstream())
    assert result == "data"


@pytest.mark.asyncio
async def test_guard_propagates_upstream_exception():
    """Guard re-raises exceptions from the upstream coroutine unchanged."""

    async def failing_upstream():
        raise UpstreamNetworkError()

    mock_request = MagicMock()
    mock_request.is_disconnected = AsyncMock(return_value=False)

    with pytest.raises(UpstreamNetworkError):
        await run_with_disconnect_guard(mock_request, failing_upstream())


@pytest.mark.asyncio
async def test_upstream_service_propagates_cancelled_error():
    """CancelledError from asyncio task cancellation is not swallowed by service functions."""
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.side_effect = asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await search_locations(
            client=client,
            base_url="https://geo.example.com",
            name="X",
            count=5,
            language="en",
        )


@pytest.mark.asyncio
async def test_forecast_service_propagates_cancelled_error():
    """CancelledError propagates through fetch_forecast without being caught."""
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.side_effect = asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await fetch_forecast(
            client=client,
            base_url="https://api.example.com",
            latitude=0.0,
            longitude=0.0,
            timezone="auto",
            temperature_unit="celsius",
            wind_speed_unit="kmh",
            forecast_days=7,
        )


# ---------------------------------------------------------------------------
# AC3 — Statelessness: successive calls produce independent response objects
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_successive_geocoding_calls_return_independent_objects():
    client_a = AsyncMock(spec=httpx.AsyncClient)
    client_a.get.return_value = _make_response(_geo_payload(1))
    client_b = AsyncMock(spec=httpx.AsyncClient)
    client_b.get.return_value = _make_response(_geo_payload(2, 3))

    result_a = await search_locations(client=client_a, base_url="https://geo.example.com", name="A", count=5, language="en")
    result_b = await search_locations(client=client_b, base_url="https://geo.example.com", name="B", count=5, language="en")

    assert result_a is not result_b
    assert result_a.results is not result_b.results
    assert len(result_a.results) == 1
    assert len(result_b.results) == 2
    assert result_a.results[0].id == 1
    assert result_b.results[0].id == 2


@pytest.mark.asyncio
async def test_successive_forecast_calls_return_independent_objects():
    payload_a = _forecast_payload()
    payload_a["current"]["temperature_2m"] = 10.0
    payload_b = _forecast_payload()
    payload_b["current"]["temperature_2m"] = 30.0

    client_a = AsyncMock(spec=httpx.AsyncClient)
    client_a.get.return_value = _make_response(payload_a)
    client_b = AsyncMock(spec=httpx.AsyncClient)
    client_b.get.return_value = _make_response(payload_b)

    result_a = await _fetch(client_a)
    result_b = await _fetch(client_b)

    assert result_a is not result_b
    assert result_a.current is not result_b.current
    assert result_a.current.temperature == 10.0
    assert result_b.current.temperature == 30.0


@pytest.mark.asyncio
async def test_forecast_daily_list_is_not_shared_across_calls():
    client_a = AsyncMock(spec=httpx.AsyncClient)
    client_a.get.return_value = _make_response(_forecast_payload())
    client_b = AsyncMock(spec=httpx.AsyncClient)
    client_b.get.return_value = _make_response(_forecast_payload())

    result_a = await _fetch(client_a)
    result_b = await _fetch(client_b)

    assert result_a.daily is not result_b.daily
    assert result_a.hourly is not result_b.hourly
