from fastapi import APIRouter

from app.config import settings
from app.schemas.common import HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    response_model=HealthResponse,
    summary="Health check",
    description="Returns the service status and current version. Use this endpoint to verify the API is reachable and running.",
)
async def health_check() -> HealthResponse:
    return HealthResponse(status="ok", version=settings.app_version)
