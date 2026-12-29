import pytest
from unittest.mock import AsyncMock, patch
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError

BASE_URL = "http://test"
FORECAST_URL = "/api/v1/weather/forecast"
LOCATION_PARAMS = "latitude=51.5&longitude=-0.12"

MOCK_CLIENT = AsyncMock()


@pytest.fixture(autouse=True)
def set_app_http_client():
    app.state.http_client = MOCK_CLIENT
    yield


def _make_forecast_response():
    from app.schemas.weather import CurrentConditions, ForecastResponse, UnitsMetadata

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
        units=UnitsMetadata(temperature_unit="celsius", wind_speed_unit="kmh"),
    )


async def _get(params: str):
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
        return await client.get(f"{FORECAST_URL}?{params}")


@pytest.mark.asyncio
async def test_forecast_returns_data():
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(return_value=_make_forecast_response()),
    ):
        response = await _get(LOCATION_PARAMS)

    assert response.status_code == 200
    body = response.json()
    assert "current" in body
    assert "daily" in body
    assert "hourly" in body


@pytest.mark.asyncio
async def test_forecast_network_error_returns_503():
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(side_effect=UpstreamNetworkError()),
    ):
        response = await _get(LOCATION_PARAMS)

    assert response.status_code == 503
    body = response.json()
    assert body["detail"] == "Could not reach the weather service"
    assert "ConnectError" not in body["detail"]
    assert "Traceback" not in body["detail"]


@pytest.mark.asyncio
async def test_forecast_timeout_returns_504():
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(side_effect=UpstreamTimeoutError()),
    ):
        response = await _get(LOCATION_PARAMS)

    assert response.status_code == 504
    assert response.json()["detail"] == "The weather service did not respond in time"


@pytest.mark.asyncio
async def test_forecast_upstream_500_returns_502():
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(side_effect=UpstreamServerError(status_code=500)),
    ):
        response = await _get(LOCATION_PARAMS)

    assert response.status_code == 502
    assert response.json()["detail"] == "Weather service is currently unavailable"


@pytest.mark.asyncio
async def test_error_detail_contains_no_sensitive_data():
    with patch(
        "app.api.v1.routes.weather.weather_service.fetch_forecast",
        new=AsyncMock(side_effect=UpstreamTimeoutError()),
    ):
        response = await _get(LOCATION_PARAMS)

    detail = response.json()["detail"]
    assert "token" not in detail.lower()
    assert "api_key" not in detail.lower()
    assert "stack" not in detail.lower()
    assert "exception" not in detail.lower()
