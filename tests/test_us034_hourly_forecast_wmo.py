"""US-034: Use Centralized Weather Code Mapping in Hourly Forecast UI with Day/Night Icons.

Three tests cover the three acceptance criteria:
  AC1 — weather_code 80 with is_day False produces the nighttime icon variant and correct label
  AC2 — null or unknown weather_code falls back to the fallback label, icon, and alt text
  AC3 — weather_alt_text is non-empty, descriptive, and matches weather_label for all codes
         tested with is_day=False to exercise the night branch of the mapping
"""

from app.services.weather import _map_forecast


def _make_raw(codes: list, is_day_flags: list) -> dict:
    n = len(codes)
    return {
        "current": {
            "time": "2024-06-01T14:00",
            "temperature_2m": 20.0,
            "apparent_temperature": 18.0,
            "relative_humidity_2m": 60,
            "wind_speed_10m": 10.0,
            "precipitation": 0.0,
            "weather_code": 1,
            "is_day": 1,
        },
        "daily": {
            "time": ["2024-06-01"],
            "weather_code": [1],
            "temperature_2m_max": [25.0],
            "temperature_2m_min": [15.0],
            "precipitation_sum": [0.0],
        },
        "hourly": {
            "time": [f"2024-06-01T{i:02d}:00" for i in range(n)],
            "temperature_2m": [18.0] * n,
            "weather_code": codes,
            "precipitation_probability": [5] * n,
            "precipitation": [0.0] * n,
            "wind_speed_10m": [10.0] * n,
            "is_day": is_day_flags,
        },
    }


def test_ac1_code_80_night_produces_nighttime_icon_and_label():
    """AC1: hourly entry with weather_code 80 and is_day=False uses nighttime icon variant."""
    result = _map_forecast(_make_raw([80], [0]))
    hour = result.hourly[0]
    assert hour.weather_code == 80
    assert hour.weather_label == "Slight rain showers"
    assert "rain" in hour.weather_icon
    assert "night" in hour.weather_icon
    assert "day" not in hour.weather_icon
    assert hour.weather_alt_text != ""
    assert hour.weather_alt_text == hour.weather_label
    assert hour.is_day is False


def test_ac2_none_code_night_falls_back():
    """AC2: hourly entry with None weather_code returns fallback label/icon and unavailable alt text."""
    result = _map_forecast(_make_raw([None], [0]))
    hour = result.hourly[0]
    assert hour.weather_label == "Unknown"
    assert hour.weather_icon == "unknown-night"
    assert hour.weather_alt_text == "Weather data unavailable"


def test_ac2_unknown_code_night_falls_back():
    """AC2: hourly entry with an unrecognised code returns fallback label and night icon."""
    result = _map_forecast(_make_raw([9999], [0]))
    hour = result.hourly[0]
    assert hour.weather_label == "Unknown"
    assert hour.weather_icon == "unknown-night"
    assert hour.weather_alt_text == "Unknown"


def test_ac3_weather_alt_text_matches_label_for_all_documented_codes_night():
    """AC3: weather_alt_text equals weather_label and is non-empty for all documented codes
    when is_day=False, exercising the night branch of the centralized mapping."""
    documented_codes = [
        0, 1, 2, 3,
        45, 48,
        51, 53, 55, 56, 57,
        61, 63, 65, 66, 67,
        71, 73, 75, 77,
        80, 81, 82, 85, 86,
        95, 96, 99,
    ]
    is_day_flags = [0] * len(documented_codes)
    result = _map_forecast(_make_raw(documented_codes, is_day_flags))
    for hour in result.hourly:
        assert hour.weather_alt_text != "", f"Empty alt text for code {hour.weather_code}"
        assert hour.weather_alt_text == hour.weather_label, (
            f"Alt text '{hour.weather_alt_text}' != label '{hour.weather_label}' "
            f"for code {hour.weather_code}"
        )
        assert "night" in hour.weather_icon, (
            f"Expected night icon for code {hour.weather_code}, got '{hour.weather_icon}'"
        )
