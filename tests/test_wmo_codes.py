import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services.wmo_codes import get_wmo_mapping

BASE_URL = "http://test"
WMO_URL = "/api/v1/weather/wmo-mapping"


# ---------------------------------------------------------------------------
# Unit tests for the core mapping module (acceptance criteria 1–4)
# ---------------------------------------------------------------------------


def test_known_code_day_returns_correct_label_and_day_icon():
    """AC: code=1, is_day=True → correct label and day icon variant."""
    label, icon, is_fallback = get_wmo_mapping(1, is_day=True)
    assert label == "Mainly clear"
    assert "day" in icon
    assert is_fallback is False


def test_known_code_night_returns_correct_label_and_night_icon():
    """AC: code=1, is_day=False → correct label and night icon variant."""
    label, icon, is_fallback = get_wmo_mapping(1, is_day=False)
    assert label == "Mainly clear"
    assert "night" in icon
    assert is_fallback is False


def test_unknown_code_returns_fallback():
    """AC: code=999 (unknown) → fallback label and icon."""
    label, icon, is_fallback = get_wmo_mapping(999, is_day=True)
    assert label == "Unknown"
    assert is_fallback is True


def test_none_code_returns_fallback():
    """AC: code=None (missing) → fallback label and icon."""
    label, icon, is_fallback = get_wmo_mapping(None, is_day=True)
    assert label == "Unknown"
    assert is_fallback is True


def test_all_documented_codes_resolve_without_fallback():
    """AC: every documented WMO code maps to a non-fallback result."""
    documented_codes = [
        0, 1, 2, 3,
        45, 48,
        51, 53, 55, 56, 57,
        61, 63, 65, 66, 67,
        71, 73, 75, 77,
        80, 81, 82, 85, 86,
        95, 96, 99,
    ]
    for code in documented_codes:
        label, icon, is_fallback = get_wmo_mapping(code, is_day=True)
        assert is_fallback is False, f"Code {code} unexpectedly returned fallback"
        assert label, f"Code {code} returned empty label"
        assert icon, f"Code {code} returned empty icon"


def test_multiple_callers_receive_consistent_results():
    """AC: calling the module multiple times with the same args returns identical results."""
    result_a = get_wmo_mapping(61, is_day=True)
    result_b = get_wmo_mapping(61, is_day=True)
    assert result_a == result_b


def test_day_and_night_icons_differ_for_same_code():
    """Day and night variants are distinct for codes that have them."""
    _, day_icon, _ = get_wmo_mapping(0, is_day=True)
    _, night_icon, _ = get_wmo_mapping(0, is_day=False)
    assert day_icon != night_icon


# ---------------------------------------------------------------------------
# HTTP route tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_route_known_code_day():
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
        response = await client.get(WMO_URL, params={"code": 1, "is_day": True})
    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "Mainly clear"
    assert "day" in body["icon"]
    assert body["is_fallback"] is False


@pytest.mark.asyncio
async def test_route_known_code_night():
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
        response = await client.get(WMO_URL, params={"code": 1, "is_day": False})
    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "Mainly clear"
    assert "night" in body["icon"]
    assert body["is_fallback"] is False


@pytest.mark.asyncio
async def test_route_unknown_code_returns_fallback():
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
        response = await client.get(WMO_URL, params={"code": 999})
    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "Unknown"
    assert body["is_fallback"] is True


@pytest.mark.asyncio
async def test_route_omitted_code_returns_fallback():
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
        response = await client.get(WMO_URL)
    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "Unknown"
    assert body["is_fallback"] is True
