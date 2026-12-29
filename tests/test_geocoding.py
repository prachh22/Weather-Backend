import pytest
from unittest.mock import AsyncMock, patch
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError

BASE_URL = "http://test"
SEARCH_URL = "/api/v1/geocoding/search"

MOCK_CLIENT = AsyncMock()


@pytest.fixture(autouse=True)
def set_app_http_client():
    app.state.http_client = MOCK_CLIENT
    yield


async def _get(params: str) -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
        return await client.get(f"{SEARCH_URL}?{params}")


@pytest.mark.asyncio
async def test_search_returns_results():
    with patch(
        "app.api.v1.routes.geocoding.geocoding_service.search_locations",
        new=AsyncMock(
            return_value=type(
                "GR",
                (),
                {
                    "results": [
                        type(
                            "LR",
                            (),
                            {
                                "id": 1,
                                "name": "London",
                                "display_name": "London, England, United Kingdom",
                                "region": "England",
                                "country": "United Kingdom",
                                "latitude": 51.5,
                                "longitude": -0.12,
                                "timezone": "Europe/London",
                                "model_dump": lambda self: {
                                    "id": 1,
                                    "name": "London",
                                    "display_name": "London, England, United Kingdom",
                                    "region": "England",
                                    "country": "United Kingdom",
                                    "latitude": 51.5,
                                    "longitude": -0.12,
                                    "timezone": "Europe/London",
                                },
                            },
                        )()
                    ]
                },
            )()
        ),
    ):
        response = await _get("name=London")

    assert response.status_code == 200
    body = response.json()
    assert "results" in body


@pytest.mark.asyncio
async def test_search_empty_name_returns_400():
    response = await _get("name=")
    assert response.status_code == 400
    assert response.json()["detail"] == "Location name must not be empty"


@pytest.mark.asyncio
async def test_search_whitespace_name_returns_400():
    response = await _get("name=%20%20")
    assert response.status_code == 400
    assert response.json()["detail"] == "Location name must not be empty"


@pytest.mark.asyncio
async def test_search_network_error_returns_503():
    with patch(
        "app.api.v1.routes.geocoding.geocoding_service.search_locations",
        new=AsyncMock(side_effect=UpstreamNetworkError()),
    ):
        response = await _get("name=London")

    assert response.status_code == 503
    body = response.json()
    assert body["detail"] == "Could not reach the weather service"
    assert "ConnectError" not in body["detail"]
    assert "Traceback" not in body["detail"]


@pytest.mark.asyncio
async def test_search_timeout_returns_504():
    with patch(
        "app.api.v1.routes.geocoding.geocoding_service.search_locations",
        new=AsyncMock(side_effect=UpstreamTimeoutError()),
    ):
        response = await _get("name=London")

    assert response.status_code == 504
    assert response.json()["detail"] == "The weather service did not respond in time"


@pytest.mark.asyncio
async def test_search_upstream_500_returns_502():
    with patch(
        "app.api.v1.routes.geocoding.geocoding_service.search_locations",
        new=AsyncMock(side_effect=UpstreamServerError(status_code=500)),
    ):
        response = await _get("name=London")

    assert response.status_code == 502
    assert response.json()["detail"] == "Weather service is currently unavailable"


@pytest.mark.asyncio
async def test_search_no_results_returns_empty_list():
    from app.schemas.geocoding import GeocodingResponse

    with patch(
        "app.api.v1.routes.geocoding.geocoding_service.search_locations",
        new=AsyncMock(return_value=GeocodingResponse(results=[])),
    ):
        response = await _get("name=Zzzxxx99")

    assert response.status_code == 200
    assert response.json()["results"] == []


@pytest.mark.asyncio
async def test_error_detail_contains_no_sensitive_data():
    with patch(
        "app.api.v1.routes.geocoding.geocoding_service.search_locations",
        new=AsyncMock(side_effect=UpstreamNetworkError()),
    ):
        response = await _get("name=London")

    detail = response.json()["detail"]
    assert "token" not in detail.lower()
    assert "api_key" not in detail.lower()
    assert "stack" not in detail.lower()
    assert "exception" not in detail.lower()
