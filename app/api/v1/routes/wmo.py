from fastapi import APIRouter

from app.schemas.weather import WmoMappingResult
from app.services.wmo_codes import get_wmo_mapping

router = APIRouter(prefix="/weather", tags=["Weather"])


@router.get(
    "/wmo-mapping",
    response_model=WmoMappingResult,
    summary="Map a WMO weather code to a label and icon",
    description=(
        "Returns the human-readable label and icon identifier for the given WMO weather code "
        "and time-of-day. Unknown or omitted codes return the fallback label and icon."
    ),
)
def get_wmo_code_mapping(
    code: int | None = None,
    is_day: bool = True,
) -> WmoMappingResult:
    label, icon, is_fallback = get_wmo_mapping(code, is_day)
    return WmoMappingResult(label=label, icon=icon, is_fallback=is_fallback)
