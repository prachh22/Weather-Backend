"""Tests for US-026: User can select Metric or Imperial unit presets.

Covers:
- preset=metric → celsius + kmh forwarded upstream; response units echo them
- preset=imperial → fahrenheit + mph forwarded upstream; response units echo them
- Explicit individual params override the preset
- No preset, no explicit params → defaults to celsius + kmh
- units.precipitation_unit is always "mm"
- HTTP route tests for both presets
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import ASGITransport, AsyncClient

import httpx

from app.main import app
from app.schemas.weather import UnitsMetadata
from app.services.weather import _map_forecast, fetch_forecast

BASE_URL = "http://test"
FORECAST_URL = "/api/v1/weather/forecast"
LOCATION_PARAMS = "latitude=51.5&longitude=-0.12"


# ---------------------------------------------------------------------------
# Helpers shared with service-layer tests
# ---------------------------------------------------------------------------

def _full_raw() -> dict:
    return {
        "current": {
            "time": "2024-06-01T12:00",
            "temperature_2m": 20.5,
            "apparent_temperature": 19.0,
            "relative_humidity_2m": 65,
            "wind_speed_10m": 14.4,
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


def _make_http_response(payload: dict) -> MagicMock:
    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = 200
    mock_resp.json.return_value = payload
    mock_resp.raise_for_status = MagicMock()
    return mock_resp


async def _call_fetch(payload: dict, **kwargs):
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.return_value = _make_http_response(payload)
    defaults = dict(
        client=mock_client,
        base_url="https://api.example.com",
        latitude=51.5,
        longitude=-0.12,
        timezone="auto",
        temperature_unit="celsius",
        wind_speed_unit="kmh",
        forecast_days=7,
    )
    defaults.update(kwargs)
    result = await fetch_forecast(**defaults)
    return result, mock_client.get.call_args


@pytest.fixture(autouse=True)
def set_app_http_client():
    app.state.http_client = AsyncMock()
    yield


# ---------------------------------------------------------------------------
# _map_forecast: units field populated correctly
# ---------------------------------------------------------------------------


def test_map_forecast_units_defaults_to_celsius_kmh():
    result = _map_forecast(_full_raw())
    assert result.units.temperature_unit == "celsius"
    assert result.units.wind_speed_unit == "kmh"
    assert result.units.precipitation_unit == "mm"


def test_map_forecast_units_reflects_celsius_kmh():
    result = _map_forecast(_full_raw(), temperature_unit="celsius", wind_speed_unit="kmh")
    assert result.units.temperature_unit == "celsius"
    assert result.units.wind_speed_unit == "kmh"


def test_map_forecast_units_reflects_fahrenheit_mph():
    result = _map_forecast(_full_raw(), temperature_unit="fahrenheit", wind_speed_unit="mph")
    assert result.units.temperature_unit == "fahrenheit"
    assert result.units.wind_speed_unit == "mph"
    assert result.units.precipitation_unit == "mm"


def test_map_forecast_precipitation_unit_always_mm():
    for temp, wind in [("celsius", "kmh"), ("fahrenheit", "mph")]:
        result = _map_forecast(_full_raw(), temperature_unit=temp, wind_speed_unit=wind)
        assert result.units.precipitation_unit == "mm"


# ---------------------------------------------------------------------------
# fetch_forecast: upstream receives and echoes unit params
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fetch_forecast_metric_units_forwarded_to_upstream():
    _, call_args = await _call_fetch(_full_raw(), temperature_unit="celsius", wind_speed_unit="kmh")
    params = call_args.kwargs["params"]
    assert params["temperature_unit"] == "celsius"
    assert params["wind_speed_unit"] == "kmh"


@pytest.mark.asyncio
async def test_fetch_forecast_metric_units_echoed_in_response():
    result, _ = await _call_fetch(_full_raw(), temperature_unit="celsius", wind_speed_unit="kmh")
    assert result.units.temperature_unit == "celsius"
    assert result.units.wind_speed_unit == "kmh"
    assert result.units.precipitation_unit == "mm"


@pytest.mark.asyncio
async def test_fetch_forecast_imperial_units_forwarded_to_upstream():
    _, call_args = await _call_fetch(_full_raw(), temperature_unit="fahrenheit", wind_speed_unit="mph")
    params = call_args.kwargs["params"]
    assert params["temperature_unit"] == "fahrenheit"
    assert params["wind_speed_unit"] == "mph"


@pytest.mark.asyncio
async def test_fetch_forecast_imperial_units_echoed_in_response():
    result, _ = await _call_fetch(_full_raw(), temperature_unit="fahrenheit", wind_speed_unit="mph")
    assert result.units.temperature_unit == "fahrenheit"
    assert result.units.wind_speed_unit == "mph"
    assert result.units.precipitation_unit == "mm"


# ---------------------------------------------------------------------------
# HTTP route: preset query param resolves units correctly
# ---------------------------------------------------------------------------


async def _get(params: str):
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
        return await client.get(f"{FORECAST_URL}?{params}")


def _make_route_response(temp: str = "celsius", wind: str = "kmh"):
    from app.schemas.weather import CurrentConditions, ForecastResponse

    return ForecastResponse(
        current=CurrentConditions(
            temperature=15.0,
            apparent_temperature=13.0,
            humidity=72,
            wind_speed=20.0,
            precipitation=0.0,
            weather_code=1,
            is_day=True,
            timestamp="2024-01-01T12:00",
        ),
        daily=[],
        hourly=[],
        units=UnitsMetadata(temperature_unit=temp, wind_speed_unit=wind),
    )


@pytest.mark.asyncio
async def test_route_preset_metric_returns_200_with_celsius_kmh():
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(return_value=_make_route_response("celsius", "kmh")),
    ) as mock_fetch:
        response = await _get(f"{LOCATION_PARAMS}&preset=metric")

    assert response.status_code == 200
    body = response.json()
    assert body["units"]["temperature_unit"] == "celsius"
    assert body["units"]["wind_speed_unit"] == "kmh"
    assert body["units"]["precipitation_unit"] == "mm"
    call_kwargs = mock_fetch.call_args.kwargs
    assert call_kwargs["temperature_unit"] == "celsius"
    assert call_kwargs["wind_speed_unit"] == "kmh"


@pytest.mark.asyncio
async def test_route_preset_imperial_returns_200_with_fahrenheit_mph():
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(return_value=_make_route_response("fahrenheit", "mph")),
    ) as mock_fetch:
        response = await _get(f"{LOCATION_PARAMS}&preset=imperial")

    assert response.status_code == 200
    body = response.json()
    assert body["units"]["temperature_unit"] == "fahrenheit"
    assert body["units"]["wind_speed_unit"] == "mph"
    assert body["units"]["precipitation_unit"] == "mm"
    call_kwargs = mock_fetch.call_args.kwargs
    assert call_kwargs["temperature_unit"] == "fahrenheit"
    assert call_kwargs["wind_speed_unit"] == "mph"


@pytest.mark.asyncio
async def test_route_no_preset_defaults_celsius_kmh():
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(return_value=_make_route_response("celsius", "kmh")),
    ) as mock_fetch:
        response = await _get(LOCATION_PARAMS)

    assert response.status_code == 200
    call_kwargs = mock_fetch.call_args.kwargs
    assert call_kwargs["temperature_unit"] == "celsius"
    assert call_kwargs["wind_speed_unit"] == "kmh"


@pytest.mark.asyncio
async def test_route_explicit_param_overrides_imperial_preset():
    """preset=imperial but temperature_unit=celsius → celsius forwarded, mph from preset."""
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(return_value=_make_route_response("celsius", "mph")),
    ) as mock_fetch:
        response = await _get(f"{LOCATION_PARAMS}&preset=imperial&temperature_unit=celsius")

    assert response.status_code == 200
    call_kwargs = mock_fetch.call_args.kwargs
    assert call_kwargs["temperature_unit"] == "celsius"
    assert call_kwargs["wind_speed_unit"] == "mph"


@pytest.mark.asyncio
async def test_route_explicit_param_overrides_metric_preset():
    """preset=metric but wind_speed_unit=mph → mph forwarded, celsius from preset."""
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(return_value=_make_route_response("celsius", "mph")),
    ) as mock_fetch:
        response = await _get(f"{LOCATION_PARAMS}&preset=metric&wind_speed_unit=mph")

    assert response.status_code == 200
    call_kwargs = mock_fetch.call_args.kwargs
    assert call_kwargs["temperature_unit"] == "celsius"
    assert call_kwargs["wind_speed_unit"] == "mph"
