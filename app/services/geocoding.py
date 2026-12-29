import httpx

from app.schemas.geocoding import GeocodingResponse, LocationResult
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError


def _build_display_name(raw: dict) -> str:
    parts = [raw.get("name"), raw.get("admin1"), raw.get("country")]
    return ", ".join(p for p in parts if p)


def _map_result(raw: dict) -> LocationResult:
    return LocationResult(
        id=raw.get("id", 0),
        name=raw.get("name", ""),
        display_name=_build_display_name(raw),
        region=raw.get("admin1"),
        country=raw.get("country"),
        latitude=raw.get("latitude", 0.0),
        longitude=raw.get("longitude", 0.0),
        timezone=raw.get("timezone"),
    )


async def search_locations(
    client: httpx.AsyncClient,
    base_url: str,
    name: str,
    count: int,
    language: str,
) -> GeocodingResponse:
    try:
        response = await client.get(
            f"{base_url}/search",
            params={"name": name, "count": count, "language": language, "format": "json"},
        )
        response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise UpstreamTimeoutError() from exc
    except httpx.ConnectError as exc:
        raise UpstreamNetworkError() from exc
    except httpx.HTTPStatusError as exc:
        raise UpstreamServerError(status_code=exc.response.status_code) from exc

    raw_results = response.json().get("results") or []
    return GeocodingResponse(results=[_map_result(r) for r in raw_results])
