from fastapi import APIRouter, HTTPException, Request

from app import services
from app.api.v1.routes._guards import run_with_disconnect_guard
from app.config import settings
from app.schemas.geocoding import GeocodingResponse
from app.schemas.common import ErrorResponse
from app.services import geocoding as geocoding_service
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError

router = APIRouter(prefix="/geocoding", tags=["Geocoding"])


def _handle_upstream_error(exc: Exception) -> None:
    if isinstance(exc, UpstreamNetworkError):
        raise HTTPException(status_code=503, detail="Could not reach the weather service")
    if isinstance(exc, UpstreamTimeoutError):
        raise HTTPException(status_code=504, detail="The weather service did not respond in time")
    if isinstance(exc, UpstreamServerError):
        raise HTTPException(status_code=502, detail="Weather service is currently unavailable")


@router.get(
    "/search",
    response_model=GeocodingResponse,
    responses={
        400: {"model": ErrorResponse},
        499: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
    summary="Search for locations by name",
    description="Query the Open-Meteo geocoding API for matching places. Returns up to 5 results differentiated by region and country.",
)
async def search_locations(
    request: Request,
    name: str,
    count: int = 5,
    language: str = "en",
) -> GeocodingResponse:
    if not name.strip():
        raise HTTPException(status_code=400, detail="Location name must not be empty")

    try:
        return await run_with_disconnect_guard(
            request,
            geocoding_service.search_locations(
                client=request.app.state.http_client,
                base_url=settings.geocoding_api_url,
                name=name.strip(),
                count=count,
                language=language,
            ),
        )
    except (UpstreamNetworkError, UpstreamTimeoutError, UpstreamServerError) as exc:
        _handle_upstream_error(exc)
