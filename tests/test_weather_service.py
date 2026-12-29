"""Service-layer tests for app.services.weather.

Covers all four acceptance criteria for US-004:
  AC1 — correct parameters sent to upstream and response mapped for UI
  AC2 — timezone passed through (auto or explicit)
  AC3 — null/missing/partial fields handled without crash
  AC4 — unit changes reflected in upstream request params
"""

import json
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.services.weather import _map_forecast, fetch_forecast
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _full_raw() -> dict:
    """Minimal but complete raw Open-Meteo forecast payload."""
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
            "time": ["2024-06-01", "2024-06-02"],
            "weather_code": [1, 61],
            "temperature_2m_max": [22.0, 18.0],
            "temperature_2m_min": [14.0, 11.5],
            "precipitation_sum": [0.0, 3.2],
        },
        "hourly": {
            "time": ["2024-06-01T00:00", "2024-06-01T01:00"],
            "temperature_2m": [15.0, 14.5],
            "weather_code": [0, 1],
            "precipitation_probability": [5, 10],
            "precipitation": [0.0, 0.0],
            "wind_speed_10m": [10.0, 11.0],
            "is_day": [0, 0],
        },
    }


def _make_http_response(payload: dict, status_code: int = 200) -> MagicMock:
    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = status_code
    mock_resp.json.return_value = payload
    mock_resp.raise_for_status = MagicMock()
    return mock_resp


async def _call_fetch(
    payload: dict,
    *,
    latitude: float = 51.5,
    longitude: float = -0.12,
    timezone: str = "auto",
    temperature_unit: str = "celsius",
    wind_speed_unit: str = "kmh",
    forecast_days: int = 7,
):
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.return_value = _make_http_response(payload)
    result = await fetch_forecast(
        client=mock_client,
        base_url="https://api.example.com",
        latitude=latitude,
        longitude=longitude,
        timezone=timezone,
        temperature_unit=temperature_unit,
        wind_speed_unit=wind_speed_unit,
        forecast_days=forecast_days,
    )
    return result, mock_client.get.call_args


# ---------------------------------------------------------------------------
# AC1 — correct fields mapped from full response
# ---------------------------------------------------------------------------


def test_map_forecast_maps_current_fields():
    result = _map_forecast(_full_raw())
    cur = result.current
    assert cur.temperature == 20.5
    assert cur.apparent_temperature == 19.0
    assert cur.humidity == 65
    assert cur.wind_speed == 14.4
    assert cur.precipitation == 0.0
    assert cur.weather_code == 1
    assert cur.is_day is True
    assert cur.timestamp == "2024-06-01T12:00"


def test_map_forecast_maps_daily_items():
    result = _map_forecast(_full_raw())
    assert len(result.daily) == 2
    day0 = result.daily[0]
    assert day0.date == "2024-06-01"
    assert day0.weather_code == 1
    assert day0.weather_label == "Mainly clear"
    assert day0.weather_icon == "mainly-clear-day"
    assert day0.temp_max == 22.0
    assert day0.temp_min == 14.0
    assert day0.precipitation_sum == 0.0


def test_map_forecast_maps_hourly_items():
    result = _map_forecast(_full_raw())
    assert len(result.hourly) == 2
    h0 = result.hourly[0]
    assert h0.time == "2024-06-01T00:00"
    assert h0.temperature == 15.0
    assert h0.weather_code == 0
    assert h0.weather_label == "Clear sky"
    assert h0.weather_icon == "clear-night"
    assert h0.is_day is False


@pytest.mark.asyncio
async def test_fetch_forecast_sends_all_required_params():
    """AC1: upstream call includes all required field groups and unit/location params."""
    _, call_args = await _call_fetch(
        _full_raw(),
        latitude=48.85,
        longitude=2.35,
        temperature_unit="celsius",
        wind_speed_unit="kmh",
        forecast_days=7,
    )
    params = call_args.kwargs.get("params") or call_args.args[1] if len(call_args.args) > 1 else call_args.kwargs["params"]
    assert params["latitude"] == 48.85
    assert params["longitude"] == 2.35
    assert params["forecast_days"] == 7
    assert "temperature_2m" in params["current"]
    assert "apparent_temperature" in params["current"]
    assert "weather_code" in params["current"]
    assert "is_day" in params["current"]
    assert "temperature_2m" in params["hourly"]
    assert "weather_code" in params["hourly"]
    assert "weather_code" in params["daily"]
    assert "temperature_2m_max" in params["daily"]
    assert "temperature_2m_min" in params["daily"]


# ---------------------------------------------------------------------------
# AC2 — timezone passed through correctly
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fetch_forecast_passes_auto_timezone():
    _, call_args = await _call_fetch(_full_raw(), timezone="auto")
    params = call_args.kwargs["params"]
    assert params["timezone"] == "auto"


@pytest.mark.asyncio
async def test_fetch_forecast_passes_explicit_timezone():
    _, call_args = await _call_fetch(_full_raw(), timezone="Europe/London")
    params = call_args.kwargs["params"]
    assert params["timezone"] == "Europe/London"


@pytest.mark.asyncio
async def test_fetch_forecast_passes_another_explicit_timezone():
    _, call_args = await _call_fetch(_full_raw(), timezone="America/New_York")
    params = call_args.kwargs["params"]
    assert params["timezone"] == "America/New_York"


# ---------------------------------------------------------------------------
# AC3 — null / missing / partial fields handled without crash
# ---------------------------------------------------------------------------


def test_map_forecast_null_current_does_not_crash():
    data = {**_full_raw(), "current": None}
    result = _map_forecast(data)
    assert result.current.temperature is None
    assert result.current.apparent_temperature is None
    assert result.current.weather_code is None
    # is_day defaults True when current block is null
    assert isinstance(result.current.is_day, bool)


def test_map_forecast_missing_temperature_in_current():
    raw = _full_raw()
    del raw["current"]["temperature_2m"]
    result = _map_forecast(raw)
    assert result.current.temperature is None
    # other fields still present
    assert result.current.weather_code == 1


def test_map_forecast_null_daily_does_not_crash():
    data = {**_full_raw(), "daily": None}
    result = _map_forecast(data)
    assert result.daily == []


def test_map_forecast_null_hourly_does_not_crash():
    data = {**_full_raw(), "hourly": None}
    result = _map_forecast(data)
    assert result.hourly == []


def test_map_forecast_sparse_hourly_arrays():
    """Some hourly arrays shorter than time array — _safe_get returns None."""
    raw = _full_raw()
    # temperature_2m has only 1 entry but time has 2
    raw["hourly"]["temperature_2m"] = [15.0]
    raw["hourly"]["weather_code"] = []
    result = _map_forecast(raw)
    assert len(result.hourly) == 2
    assert result.hourly[0].temperature == 15.0
    assert result.hourly[1].temperature is None
    assert result.hourly[0].weather_code is None


def test_map_forecast_missing_daily_optional_fields():
    raw = _full_raw()
    del raw["daily"]["precipitation_sum"]
    result = _map_forecast(raw)
    for day in result.daily:
        assert day.precipitation_sum is None


def test_map_forecast_absent_current_does_not_crash():
    data = {k: v for k, v in _full_raw().items() if k != "current"}
    result = _map_forecast(data)
    assert result.current.temperature is None


# ---------------------------------------------------------------------------
# AC4 — unit params reflected in upstream request
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fetch_forecast_sends_celsius_kmh():
    _, call_args = await _call_fetch(
        _full_raw(), temperature_unit="celsius", wind_speed_unit="kmh"
    )
    params = call_args.kwargs["params"]
    assert params["temperature_unit"] == "celsius"
    assert params["wind_speed_unit"] == "kmh"


@pytest.mark.asyncio
async def test_fetch_forecast_sends_fahrenheit_mph():
    """AC4: switching to Imperial sends the correct unit params to upstream."""
    _, call_args = await _call_fetch(
        _full_raw(), temperature_unit="fahrenheit", wind_speed_unit="mph"
    )
    params = call_args.kwargs["params"]
    assert params["temperature_unit"] == "fahrenheit"
    assert params["wind_speed_unit"] == "mph"


@pytest.mark.asyncio
async def test_fetch_forecast_unit_change_reflected_in_mapped_response():
    """AC4: a unit change produces a fresh mapped response with no stale values."""
    result_metric, _ = await _call_fetch(
        _full_raw(), temperature_unit="celsius", wind_speed_unit="kmh"
    )
    # Provide a payload where the API has returned Fahrenheit values
    imperial_raw = _full_raw()
    imperial_raw["current"]["temperature_2m"] = 68.9  # ~20.5°C in °F
    result_imperial, _ = await _call_fetch(
        imperial_raw, temperature_unit="fahrenheit", wind_speed_unit="mph"
    )
    assert result_metric.current.temperature == 20.5
    assert result_imperial.current.temperature == 68.9


# ---------------------------------------------------------------------------
# Error propagation (guards existing behaviour)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fetch_forecast_timeout_raises_upstream_timeout():
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.side_effect = httpx.TimeoutException("timed out")
    with pytest.raises(UpstreamTimeoutError):
        await fetch_forecast(
            client=mock_client,
            base_url="https://api.example.com",
            latitude=0.0,
            longitude=0.0,
            timezone="auto",
            temperature_unit="celsius",
            wind_speed_unit="kmh",
            forecast_days=7,
        )


@pytest.mark.asyncio
async def test_fetch_forecast_connect_error_raises_upstream_network():
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.side_effect = httpx.ConnectError("refused")
    with pytest.raises(UpstreamNetworkError):
        await fetch_forecast(
            client=mock_client,
            base_url="https://api.example.com",
            latitude=0.0,
            longitude=0.0,
            timezone="auto",
            temperature_unit="celsius",
            wind_speed_unit="kmh",
            forecast_days=7,
        )


# ---------------------------------------------------------------------------
# US-007 — WMO enrichment on daily items (AC2 / AC4)
# ---------------------------------------------------------------------------


def test_map_forecast_daily_wmo_label_and_icon():
    """Daily items include weather_label and weather_icon from centralized WMO mapping."""
    result = _map_forecast(_full_raw())
    day0 = result.daily[0]  # code=1
    day1 = result.daily[1]  # code=61
    assert day0.weather_label == "Mainly clear"
    assert day0.weather_icon == "mainly-clear-day"
    assert day1.weather_label == "Slight rain"
    assert day1.weather_icon == "rain-day"


def test_map_forecast_daily_unknown_code_uses_fallback():
    """AC4: unrecognised WMO code on a daily item returns fallback label and day icon."""
    raw = _full_raw()
    raw["daily"]["weather_code"] = [9999, 0]
    result = _map_forecast(raw)
    assert result.daily[0].weather_label == "Unknown"
    assert result.daily[0].weather_icon == "unknown-day"


def test_map_forecast_daily_none_code_uses_fallback():
    """AC4: None WMO code on a daily item returns fallback label and day icon."""
    raw = _full_raw()
    raw["daily"]["weather_code"] = [None, 0]
    result = _map_forecast(raw)
    assert result.daily[0].weather_label == "Unknown"
    assert result.daily[0].weather_icon == "unknown-day"


# ---------------------------------------------------------------------------
# US-007 — WMO enrichment on hourly items (AC3 / AC4)
# ---------------------------------------------------------------------------


def test_map_forecast_hourly_wmo_label_and_icon_uses_item_is_day():
    """Hourly items get weather_label and weather_icon using their own is_day value."""
    result = _map_forecast(_full_raw())
    h0 = result.hourly[0]  # code=0, is_day=0
    h1 = result.hourly[1]  # code=1, is_day=0
    assert h0.weather_label == "Clear sky"
    assert h0.weather_icon == "clear-night"
    assert h1.weather_label == "Mainly clear"
    assert h1.weather_icon == "mainly-clear-night"


def test_map_forecast_hourly_wmo_uses_day_icon_when_is_day():
    """When hourly is_day=1, the day icon variant is used."""
    raw = _full_raw()
    raw["hourly"]["is_day"] = [1, 1]
    raw["hourly"]["weather_code"] = [0, 1]
    result = _map_forecast(raw)
    assert result.hourly[0].weather_icon == "clear-day"
    assert result.hourly[1].weather_icon == "mainly-clear-day"


def test_map_forecast_hourly_unknown_code_uses_fallback():
    """AC4: unknown WMO code on an hourly item returns fallback respecting is_day."""
    raw = _full_raw()
    raw["hourly"]["weather_code"] = [9999, 0]
    raw["hourly"]["is_day"] = [1, 0]
    result = _map_forecast(raw)
    assert result.hourly[0].weather_label == "Unknown"
    assert result.hourly[0].weather_icon == "unknown-day"


# ---------------------------------------------------------------------------
# US-007 — Hourly date filtering (AC3)
# ---------------------------------------------------------------------------


def _two_day_raw() -> dict:
    """Raw payload with 4 hourly entries spanning two calendar days."""
    raw = _full_raw()
    raw["hourly"] = {
        "time": [
            "2024-06-01T22:00",
            "2024-06-01T23:00",
            "2024-06-02T00:00",
            "2024-06-02T01:00",
        ],
        "temperature_2m": [18.0, 17.5, 17.0, 16.5],
        "weather_code": [1, 1, 2, 2],
        "precipitation_probability": [5, 5, 10, 10],
        "precipitation": [0.0, 0.0, 0.0, 0.0],
        "wind_speed_10m": [10.0, 10.0, 11.0, 11.0],
        "is_day": [0, 0, 0, 0],
    }
    return raw


def test_map_forecast_filter_date_returns_matching_day_only():
    """AC3: filter_date restricts hourly items to the specified calendar day."""
    result = _map_forecast(_two_day_raw(), filter_date="2024-06-01")
    assert len(result.hourly) == 2
    for item in result.hourly:
        assert item.time.startswith("2024-06-01")


def test_map_forecast_filter_date_none_returns_all_hourly():
    """AC3: omitting filter_date returns all hourly items regardless of date."""
    result = _map_forecast(_two_day_raw(), filter_date=None)
    assert len(result.hourly) == 4


def test_map_forecast_filter_date_no_match_returns_empty_hourly():
    """AC3: filter_date that matches no entries returns an empty hourly list."""
    result = _map_forecast(_two_day_raw(), filter_date="2099-01-01")
    assert result.hourly == []
