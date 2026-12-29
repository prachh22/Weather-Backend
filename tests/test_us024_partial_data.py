"""US-024: Handle missing, null, or partial API response fields gracefully.

Covers all four acceptance criteria:
  AC1 — App does not crash on missing or null blocks/fields in forecast data
  AC2 — Null metric fields are returned as None, not zero
  AC3 — Partially available responses render available data with missing fields as None
  AC4 — Null weather_code produces accessible alt text "Weather data unavailable"
"""

from app.services.weather import _map_forecast


def _full_raw() -> dict:
    return {
        "current": {
            "time": "2024-06-01T12:00",
            "temperature_2m": 20.5,
            "apparent_temperature": 19.0,
            "relative_humidity_2m": 65,
            "wind_speed_10m": 14.4,
            "precipitation": 0.0,
            "weather_code": 1,
            "is_day": 1,
        },
        "daily": {
            "time": ["2024-06-01", "2024-06-02"],
            "weather_code": [1, 61],
            "temperature_2m_max": [22.0, 18.0],
            "temperature_2m_min": [14.0, 11.5],
            "precipitation_sum": [0.0, 3.2],
        },
        "hourly": {
            "time": ["2024-06-01T00:00", "2024-06-01T01:00"],
            "temperature_2m": [15.0, 14.5],
            "weather_code": [0, 1],
            "precipitation_probability": [5, 10],
            "precipitation": [0.0, 0.0],
            "wind_speed_10m": [10.0, 11.0],
            "is_day": [0, 0],
        },
    }


# ---------------------------------------------------------------------------
# AC1 — App does not crash on missing or null blocks/fields
# ---------------------------------------------------------------------------


def test_null_current_block_does_not_crash():
    result = _map_forecast({**_full_raw(), "current": None})
    assert result.current.temperature is None
    assert result.current.apparent_temperature is None
    assert result.current.humidity is None
    assert result.current.wind_speed is None
    assert result.current.precipitation is None
    assert result.current.weather_code is None


def test_absent_current_block_does_not_crash():
    data = {k: v for k, v in _full_raw().items() if k != "current"}
    result = _map_forecast(data)
    assert result.current.temperature is None


def test_null_daily_block_does_not_crash():
    result = _map_forecast({**_full_raw(), "daily": None})
    assert result.daily == []


def test_null_hourly_block_does_not_crash():
    result = _map_forecast({**_full_raw(), "hourly": None})
    assert result.hourly == []


def test_null_temperature_in_current_does_not_crash():
    raw = _full_raw()
    raw["current"]["temperature_2m"] = None
    result = _map_forecast(raw)
    assert result.current.temperature is None
    assert result.current.weather_code == 1


def test_null_temperature_in_hourly_does_not_crash():
    raw = _full_raw()
    raw["hourly"]["temperature_2m"] = [None, None]
    result = _map_forecast(raw)
    assert result.hourly[0].temperature is None
    assert result.hourly[1].temperature is None


def test_null_temp_max_in_daily_does_not_crash():
    raw = _full_raw()
    raw["daily"]["temperature_2m_max"] = [None, None]
    result = _map_forecast(raw)
    assert result.daily[0].temp_max is None
    assert result.daily[1].temp_max is None


def test_null_precipitation_in_current_does_not_crash():
    raw = _full_raw()
    raw["current"]["precipitation"] = None
    result = _map_forecast(raw)
    assert result.current.precipitation is None


def test_null_weather_code_in_current_does_not_crash():
    raw = _full_raw()
    raw["current"]["weather_code"] = None
    result = _map_forecast(raw)
    assert result.current.weather_code is None
    assert isinstance(result.current.is_day, bool)


# ---------------------------------------------------------------------------
# AC2 — Null metric fields returned as None, not zero
# ---------------------------------------------------------------------------


def test_missing_temperature_returns_none_not_zero():
    raw = _full_raw()
    del raw["current"]["temperature_2m"]
    result = _map_forecast(raw)
    assert result.current.temperature is None
    assert result.current.temperature != 0


def test_missing_precipitation_returns_none_not_zero():
    raw = _full_raw()
    del raw["current"]["precipitation"]
    result = _map_forecast(raw)
    assert result.current.precipitation is None
    assert result.current.precipitation != 0


def test_missing_humidity_returns_none_not_zero():
    raw = _full_raw()
    del raw["current"]["relative_humidity_2m"]
    result = _map_forecast(raw)
    assert result.current.humidity is None


def test_missing_wind_speed_returns_none_not_zero():
    raw = _full_raw()
    del raw["current"]["wind_speed_10m"]
    result = _map_forecast(raw)
    assert result.current.wind_speed is None


def test_missing_daily_precipitation_sum_returns_none_not_zero():
    raw = _full_raw()
    del raw["daily"]["precipitation_sum"]
    result = _map_forecast(raw)
    for day in result.daily:
        assert day.precipitation_sum is None
        assert day.precipitation_sum != 0


def test_sparse_hourly_temperature_array_returns_none_not_zero():
    raw = _full_raw()
    raw["hourly"]["temperature_2m"] = [15.0]
    result = _map_forecast(raw)
    assert result.hourly[0].temperature == 15.0
    assert result.hourly[1].temperature is None
    assert result.hourly[1].temperature != 0


# ---------------------------------------------------------------------------
# AC3 — Partial responses render available data normally
# ---------------------------------------------------------------------------


def test_partial_current_valid_fields_render_normally():
    raw = _full_raw()
    del raw["current"]["apparent_temperature"]
    del raw["current"]["precipitation"]
    result = _map_forecast(raw)
    assert result.current.temperature == 20.5
    assert result.current.humidity == 65
    assert result.current.wind_speed == 14.4
    assert result.current.weather_code == 1
    assert result.current.apparent_temperature is None
    assert result.current.precipitation is None


def test_partial_daily_valid_fields_render_normally():
    raw = _full_raw()
    del raw["daily"]["precipitation_sum"]
    result = _map_forecast(raw)
    day0 = result.daily[0]
    assert day0.temp_max == 22.0
    assert day0.temp_min == 14.0
    assert day0.weather_label == "Mainly clear"
    assert day0.precipitation_sum is None


def test_partial_hourly_valid_fields_render_normally():
    raw = _full_raw()
    del raw["hourly"]["precipitation"]
    del raw["hourly"]["wind_speed_10m"]
    result = _map_forecast(raw)
    h0 = result.hourly[0]
    assert h0.temperature == 15.0
    assert h0.weather_label == "Clear sky"
    assert h0.precipitation is None
    assert h0.wind_speed is None


def test_mixed_null_and_valid_daily_items():
    raw = _full_raw()
    raw["daily"]["temperature_2m_max"] = [22.0, None]
    raw["daily"]["temperature_2m_min"] = [None, 11.5]
    result = _map_forecast(raw)
    assert result.daily[0].temp_max == 22.0
    assert result.daily[0].temp_min is None
    assert result.daily[1].temp_max is None
    assert result.daily[1].temp_min == 11.5


# ---------------------------------------------------------------------------
# AC4 — Accessible alt text for missing weather codes
# ---------------------------------------------------------------------------


def test_null_daily_weather_code_gives_unavailable_alt_text():
    raw = _full_raw()
    raw["daily"]["weather_code"] = [None, 1]
    result = _map_forecast(raw)
    assert result.daily[0].weather_alt_text == "Weather data unavailable"
    assert result.daily[1].weather_alt_text == "Mainly clear"


def test_null_hourly_weather_code_gives_unavailable_alt_text():
    raw = _full_raw()
    raw["hourly"]["weather_code"] = [None, 0]
    result = _map_forecast(raw)
    assert result.hourly[0].weather_alt_text == "Weather data unavailable"
    assert result.hourly[1].weather_alt_text == "Clear sky"


def test_all_null_daily_codes_all_give_unavailable_alt_text():
    raw = _full_raw()
    raw["daily"]["weather_code"] = [None, None]
    result = _map_forecast(raw)
    for day in result.daily:
        assert day.weather_alt_text == "Weather data unavailable"


def test_unknown_daily_code_does_not_give_unavailable_alt_text():
    raw = _full_raw()
    raw["daily"]["weather_code"] = [9999, 1]
    result = _map_forecast(raw)
    assert result.daily[0].weather_alt_text != "Weather data unavailable"
    assert result.daily[0].weather_alt_text == "Unknown"


def test_unknown_hourly_code_does_not_give_unavailable_alt_text():
    raw = _full_raw()
    raw["hourly"]["weather_code"] = [9999, 0]
    result = _map_forecast(raw)
    assert result.hourly[0].weather_alt_text != "Weather data unavailable"
    assert result.hourly[0].weather_alt_text == "Unknown"
