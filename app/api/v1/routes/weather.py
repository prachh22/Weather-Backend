from fastapi import APIRouter, HTTPException, Request
from typing import Literal

from app.api.v1.routes._guards import run_with_disconnect_guard
from app.config import settings
from app.schemas.common import ErrorResponse
from app.schemas.weather import ForecastResponse
from app.services import weather as weather_service
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError

router = APIRouter(prefix="/weather", tags=["Weather"])


def _handle_upstream_error(exc: Exception) -> None:
    if isinstance(exc, UpstreamNetworkError):
        raise HTTPException(status_code=503, detail="Could not reach the weather service")
    if isinstance(exc, UpstreamTimeoutError):
        raise HTTPException(status_code=504, detail="The weather service did not respond in time")
    if isinstance(exc, UpstreamServerError):
        raise HTTPException(status_code=502, detail="Weather service is currently unavailable")


@router.get(
    "/forecast",
    response_model=ForecastResponse,
    responses={
        499: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
    summary="Get weather forecast for a location",
    description="Fetch current conditions, hourly forecast, and seven-day daily forecast for the given coordinates.",
)
async def get_forecast(
    request: Request,
    latitude: float,
    longitude: float,
    timezone: str = "auto",
    temperature_unit: Literal["celsius", "fahrenheit"] = "celsius",
    wind_speed_unit: Literal["kmh", "mph"] = "kmh",
    forecast_days: int = 7,
    date: str | None = None,
) -> ForecastResponse:
    try:
        return await run_with_disconnect_guard(
            request,
            weather_service.fetch_forecast(
                client=request.app.state.http_client,
                base_url=settings.forecast_api_url,
                latitude=latitude,
                longitude=longitude,
                timezone=timezone,
                temperature_unit=temperature_unit,
                wind_speed_unit=wind_speed_unit,
                forecast_days=forecast_days,
                filter_date=date,
            ),
        )
    except (UpstreamNetworkError, UpstreamTimeoutError, UpstreamServerError) as exc:
        _handle_upstream_error(exc)
