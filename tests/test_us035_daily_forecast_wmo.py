"""US-035: Use Centralized Weather Code Mapping in Daily Forecast UI.

Three tests cover the three acceptance criteria:
  AC1 — weather_code 61 produces the correct label, day icon, and non-empty alt text
  AC2 — missing/unknown weather_code falls back to the fallback label, icon, and alt text
  AC3 — weather_alt_text is non-empty, descriptive, and matches weather_label for all codes
"""

from app.services.weather import _map_forecast


def _make_raw(codes: list) -> dict:
    return {
        "current": {
            "time": "2024-06-01T12:00",
            "temperature_2m": 18.0,
            "apparent_temperature": 16.0,
            "relative_humidity_2m": 70,
            "wind_speed_10m": 12.0,
            "precipitation": 1.2,
            "weather_code": 61,
            "is_day": 1,
        },
        "daily": {
            "time": [f"2024-06-0{i + 1}" for i in range(len(codes))],
            "weather_code": codes,
            "temperature_2m_max": [20.0] * len(codes),
            "temperature_2m_min": [12.0] * len(codes),
            "precipitation_sum": [1.5] * len(codes),
        },
        "hourly": {"time": [], "temperature_2m": [], "weather_code": [],
                   "precipitation_probability": [], "precipitation": [],
                   "wind_speed_10m": [], "is_day": []},
    }


def test_ac1_code_61_produces_correct_label_day_icon_and_alt_text():
    """AC1: daily entry with weather_code 61 uses label, day icon, and non-empty alt text."""
    result = _map_forecast(_make_raw([61]))
    day = result.daily[0]
    assert day.weather_code == 61
    assert day.weather_label == "Slight rain"
    assert "rain" in day.weather_icon
    assert "day" in day.weather_icon
    assert day.weather_alt_text != ""
    assert day.weather_alt_text == day.weather_label


def test_ac2_none_code_falls_back_to_fallback_label_icon_and_alt_text():
    """AC2: daily entry with None weather_code renders fallback label/icon and unavailable alt text."""
    result = _map_forecast(_make_raw([None]))
    day = result.daily[0]
    assert day.weather_label == "Unknown"
    assert day.weather_icon == "unknown-day"
    assert day.weather_alt_text == "Weather data unavailable"


def test_ac2_unknown_code_falls_back_to_fallback_label_icon_and_alt_text():
    """AC2: daily entry with an unrecognised weather_code renders fallback label and icon."""
    result = _map_forecast(_make_raw([9999]))
    day = result.daily[0]
    assert day.weather_label == "Unknown"
    assert day.weather_icon == "unknown-day"
    assert day.weather_alt_text == "Unknown"


def test_ac3_weather_alt_text_is_non_empty_and_matches_label_for_all_documented_codes():
    """AC3: weather_alt_text equals weather_label and is non-empty for every documented code."""
    documented_codes = [
        0, 1, 2, 3,
        45, 48,
        51, 53, 55, 56, 57,
        61, 63, 65, 66, 67,
        71, 73, 75, 77,
        80, 81, 82, 85, 86,
        95, 96, 99,
    ]
    result = _map_forecast(_make_raw(documented_codes))
    for day in result.daily:
        assert day.weather_alt_text != "", f"Empty alt text for code {day.weather_code}"
        assert day.weather_alt_text == day.weather_label, (
            f"Alt text '{day.weather_alt_text}' != label '{day.weather_label}' "
            f"for code {day.weather_code}"
        )
