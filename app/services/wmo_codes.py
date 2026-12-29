"""Centralized WMO weather code to label and icon mapping."""

from __future__ import annotations

_FALLBACK_LABEL = "Unknown"
_FALLBACK_ICON_DAY = "unknown-day"
_FALLBACK_ICON_NIGHT = "unknown-night"

# Each entry: (label, day_icon, night_icon)
_WMO_MAP: dict[int, tuple[str, str, str]] = {
    0: ("Clear sky", "clear-day", "clear-night"),
    1: ("Mainly clear", "mainly-clear-day", "mainly-clear-night"),
    2: ("Partly cloudy", "partly-cloudy-day", "partly-cloudy-night"),
    3: ("Overcast", "overcast-day", "overcast-night"),
    45: ("Fog", "fog-day", "fog-night"),
    48: ("Icy fog", "fog-day", "fog-night"),
    51: ("Light drizzle", "drizzle-day", "drizzle-night"),
    53: ("Moderate drizzle", "drizzle-day", "drizzle-night"),
    55: ("Dense drizzle", "drizzle-day", "drizzle-night"),
    56: ("Light freezing drizzle", "freezing-drizzle-day", "freezing-drizzle-night"),
    57: ("Dense freezing drizzle", "freezing-drizzle-day", "freezing-drizzle-night"),
    61: ("Slight rain", "rain-day", "rain-night"),
    63: ("Moderate rain", "rain-day", "rain-night"),
    65: ("Heavy rain", "rain-day", "rain-night"),
    66: ("Light freezing rain", "freezing-rain-day", "freezing-rain-night"),
    67: ("Heavy freezing rain", "freezing-rain-day", "freezing-rain-night"),
    71: ("Slight snowfall", "snow-day", "snow-night"),
    73: ("Moderate snowfall", "snow-day", "snow-night"),
    75: ("Heavy snowfall", "snow-day", "snow-night"),
    77: ("Snow grains", "snow-grains-day", "snow-grains-night"),
    80: ("Slight rain showers", "rain-showers-day", "rain-showers-night"),
    81: ("Moderate rain showers", "rain-showers-day", "rain-showers-night"),
    82: ("Violent rain showers", "rain-showers-day", "rain-showers-night"),
    85: ("Slight snow showers", "snow-showers-day", "snow-showers-night"),
    86: ("Heavy snow showers", "snow-showers-day", "snow-showers-night"),
    95: ("Thunderstorm", "thunderstorm-day", "thunderstorm-night"),
    96: ("Thunderstorm with slight hail", "thunderstorm-hail-day", "thunderstorm-hail-night"),
    99: ("Thunderstorm with heavy hail", "thunderstorm-hail-day", "thunderstorm-hail-night"),
}


def get_wmo_mapping(code: int | None, is_day: bool = True) -> tuple[str, str, bool]:
    """Return (label, icon, is_fallback) for the given WMO code and time-of-day.

    Unknown or None codes return the fallback tuple with is_fallback=True.
    """
    entry = _WMO_MAP.get(code) if code is not None else None
    if entry is None:
        icon = _FALLBACK_ICON_DAY if is_day else _FALLBACK_ICON_NIGHT
        return (_FALLBACK_LABEL, icon, True)
    label, day_icon, night_icon = entry
    return (label, day_icon if is_day else night_icon, False)
