from typing import Literal

from pydantic import BaseModel


class WmoMappingResult(BaseModel):
    label: str
    icon: str
    is_fallback: bool


class UnitsMetadata(BaseModel):
    temperature_unit: Literal["celsius", "fahrenheit"]
    wind_speed_unit: Literal["kmh", "mph"]
    precipitation_unit: Literal["mm"] = "mm"


class CurrentConditions(BaseModel):
    temperature: float | None
    apparent_temperature: float | None
    humidity: float | None
    wind_speed: float | None
    precipitation: float | None
    weather_code: int | None
    is_day: bool
    timestamp: str | None


class DailyForecastItem(BaseModel):
    date: str
    weather_code: int | None
    weather_label: str
    weather_icon: str
    weather_alt_text: str
    temp_max: float | None
    temp_min: float | None
    precipitation_sum: float | None


class HourlyForecastItem(BaseModel):
    time: str | None
    temperature: float | None
    weather_code: int | None
    weather_label: str
    weather_icon: str
    weather_alt_text: str
    precipitation_probability: float | None
    precipitation: float | None
    wind_speed: float | None
    is_day: bool


class ForecastResponse(BaseModel):
    current: CurrentConditions
    daily: list[DailyForecastItem]
    hourly: list[HourlyForecastItem]
    units: UnitsMetadata
