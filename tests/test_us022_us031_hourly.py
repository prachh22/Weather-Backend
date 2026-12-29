"""Tests for US-022 and US-031: hourly forecast robustness.

US-022 gaps covered:
- Precipitation flows through the mapping without conversion.

US-031 gaps covered:
- Null hourly time with filter → item excluded, no crash
- Null hourly time without filter → item included with time=None
- Null time alongside valid times → valid times unaffected
"""

from app.services.weather import _map_forecast


def _base_raw() -> dict:
    return {
        "current": {
            "time": "2024-06-01T12:00",
            "temperature_2m": 20.0,
            "apparent_temperature": 19.0,
            "relative_humidity_2m": 60,
            "wind_speed_10m": 10.0,
            "precipitation": 0.0,
            "weather_code": 0,
            "is_day": 1,
        },
        "daily": {
            "time": ["2024-06-01"],
            "weather_code": [0],
            "temperature_2m_max": [22.0],
            "temperature_2m_min": [14.0],
            "precipitation_sum": [0.0],
        },
        "hourly": {
            "time": ["2024-06-01T10:00", "2024-06-01T11:00"],
            "temperature_2m": [18.0, 19.0],
            "weather_code": [0, 1],
            "precipitation_probability": [5, 10],
            "precipitation": [0.5, 1.2],
            "wind_speed_10m": [8.0, 9.0],
            "is_day": [1, 1],
        },
    }


# ---------------------------------------------------------------------------
# US-022 — Precipitation flows through mapping (always mm, no conversion)
# ---------------------------------------------------------------------------


def test_hourly_precipitation_mapped_correctly():
    result = _map_forecast(_base_raw())
    assert result.hourly[0].precipitation == 0.5
    assert result.hourly[1].precipitation == 1.2


def test_hourly_precipitation_null_when_missing_from_array():
    raw = _base_raw()
    del raw["hourly"]["precipitation"]
    result = _map_forecast(raw)
    for item in result.hourly:
        assert item.precipitation is None


def test_hourly_precipitation_null_for_short_precipitation_array():
    raw = _base_raw()
    raw["hourly"]["precipitation"] = [0.5]  # only first entry
    result = _map_forecast(raw)
    assert result.hourly[0].precipitation == 0.5
    assert result.hourly[1].precipitation is None


def test_hourly_precipitation_zero_distinct_from_null():
    """Zero precipitation is a valid value and must not be treated as missing."""
    raw = _base_raw()
    raw["hourly"]["precipitation"] = [0.0, 0.0]
    result = _map_forecast(raw)
    assert result.hourly[0].precipitation == 0.0
    assert result.hourly[1].precipitation == 0.0


# ---------------------------------------------------------------------------
# US-031 — Null time handling in _map_forecast
# ---------------------------------------------------------------------------


def test_null_time_with_filter_excluded_no_crash():
    """Null time entry must not crash and must be excluded when filter_date is set."""
    raw = _base_raw()
    raw["hourly"]["time"] = [None, "2024-06-01T11:00"]
    result = _map_forecast(raw, filter_date="2024-06-01")
    # Only the valid-time entry for 2024-06-01 should appear
    assert len(result.hourly) == 1
    assert result.hourly[0].time == "2024-06-01T11:00"


def test_null_time_without_filter_included_as_none():
    """Without a filter, a null-time entry is included with time=None."""
    raw = _base_raw()
    raw["hourly"]["time"] = [None, "2024-06-01T11:00"]
    result = _map_forecast(raw, filter_date=None)
    assert len(result.hourly) == 2
    times = [item.time for item in result.hourly]
    assert None in times
    assert "2024-06-01T11:00" in times


def test_null_time_does_not_affect_valid_entries_with_filter():
    """Valid entries are unaffected when a sibling entry has a null time."""
    raw = _base_raw()
    raw["hourly"]["time"] = ["2024-06-01T10:00", None, "2024-06-01T12:00"]
    raw["hourly"]["temperature_2m"] = [18.0, 99.0, 20.0]
    raw["hourly"]["weather_code"] = [0, 0, 0]
    raw["hourly"]["precipitation_probability"] = [5, 5, 5]
    raw["hourly"]["precipitation"] = [0.5, 0.5, 0.5]
    raw["hourly"]["wind_speed_10m"] = [8.0, 8.0, 8.0]
    raw["hourly"]["is_day"] = [1, 1, 1]
    result = _map_forecast(raw, filter_date="2024-06-01")
    assert len(result.hourly) == 2
    assert result.hourly[0].time == "2024-06-01T10:00"
    assert result.hourly[1].time == "2024-06-01T12:00"


def test_all_null_times_with_filter_returns_empty_hourly():
    """When all times are null and a filter is active, hourly list is empty."""
    raw = _base_raw()
    raw["hourly"]["time"] = [None, None]
    result = _map_forecast(raw, filter_date="2024-06-01")
    assert result.hourly == []


def test_null_time_entry_carries_precipitation_when_no_filter():
    """Null-time entries still carry their precipitation value."""
    raw = _base_raw()
    raw["hourly"]["time"] = [None]
    raw["hourly"]["temperature_2m"] = [15.0]
    raw["hourly"]["weather_code"] = [0]
    raw["hourly"]["precipitation_probability"] = [20]
    raw["hourly"]["precipitation"] = [3.5]
    raw["hourly"]["wind_speed_10m"] = [5.0]
    raw["hourly"]["is_day"] = [1]
    result = _map_forecast(raw, filter_date=None)
    assert len(result.hourly) == 1
    assert result.hourly[0].time is None
    assert result.hourly[0].precipitation == 3.5
