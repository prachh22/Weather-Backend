import httpx

from app.schemas.weather import CurrentConditions, DailyForecastItem, ForecastResponse, HourlyForecastItem, UnitsMetadata
from app.services.exceptions import UpstreamNetworkError, UpstreamServerError, UpstreamTimeoutError
from app.services.wmo_codes import get_wmo_mapping

_CURRENT_VARS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,"
    "is_day,precipitation,weather_code,wind_speed_10m"
)
_HOURLY_VARS = (
    "temperature_2m,relative_humidity_2m,precipitation_probability,"
    "precipitation,weather_code,wind_speed_10m,is_day"
)
_DAILY_VARS = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum"


def _safe_get(arr: list | None, index: int):
    if arr is None or index >= len(arr):
        return None
    return arr[index]


def _map_forecast(
    data: dict,
    filter_date: str | None = None,
    temperature_unit: str = "celsius",
    wind_speed_unit: str = "kmh",
) -> ForecastResponse:
    cur = data.get("current") or {}
    current = CurrentConditions(
        temperature=cur.get("temperature_2m"),
        apparent_temperature=cur.get("apparent_temperature"),
        humidity=cur.get("relative_humidity_2m"),
        wind_speed=cur.get("wind_speed_10m"),
        precipitation=cur.get("precipitation"),
        weather_code=cur.get("weather_code"),
        is_day=bool(cur.get("is_day", 1)),
        timestamp=cur.get("time"),
    )

    daily_raw = data.get("daily") or {}
    daily_times: list = daily_raw.get("time", [])
    daily = []
    for i, date in enumerate(daily_times):
        d_code = _safe_get(daily_raw.get("weather_code"), i)
        d_label, d_icon, _ = get_wmo_mapping(d_code, is_day=True)
        d_alt = "Weather data unavailable" if d_code is None else d_label
        daily.append(DailyForecastItem(
            date=date,
            weather_code=d_code,
            weather_label=d_label,
            weather_icon=d_icon,
            weather_alt_text=d_alt,
            temp_max=_safe_get(daily_raw.get("temperature_2m_max"), i),
            temp_min=_safe_get(daily_raw.get("temperature_2m_min"), i),
            precipitation_sum=_safe_get(daily_raw.get("precipitation_sum"), i),
        ))

    hourly_raw = data.get("hourly") or {}
    hourly_times: list = hourly_raw.get("time", [])
    hourly_is_day: list | None = hourly_raw.get("is_day")
    hourly = []
    for i in range(len(hourly_times)):
        t = hourly_times[i]
        if filter_date is not None:
            # None time cannot belong to any day — skip to avoid mixing
            if t is None or not t.startswith(filter_date):
                continue
        h_is_day = bool(_safe_get(hourly_is_day, i) or 0)
        h_code = _safe_get(hourly_raw.get("weather_code"), i)
        h_label, h_icon, _ = get_wmo_mapping(h_code, is_day=h_is_day)
        h_alt = "Weather data unavailable" if h_code is None else h_label
        hourly.append(HourlyForecastItem(
            time=t,
            temperature=_safe_get(hourly_raw.get("temperature_2m"), i),
            weather_code=h_code,
            weather_label=h_label,
            weather_icon=h_icon,
            weather_alt_text=h_alt,
            precipitation_probability=_safe_get(hourly_raw.get("precipitation_probability"), i),
            precipitation=_safe_get(hourly_raw.get("precipitation"), i),
            wind_speed=_safe_get(hourly_raw.get("wind_speed_10m"), i),
            is_day=h_is_day,
        ))

    return ForecastResponse(
        current=current,
        daily=daily,
        hourly=hourly,
        units=UnitsMetadata(temperature_unit=temperature_unit, wind_speed_unit=wind_speed_unit),
    )


async def fetch_forecast(
    client: httpx.AsyncClient,
    base_url: str,
    latitude: float,
    longitude: float,
    timezone: str,
    temperature_unit: str,
    wind_speed_unit: str,
    forecast_days: int,
    filter_date: str | None = None,
) -> ForecastResponse:
    try:
        response = await client.get(
            f"{base_url}/forecast",
            params={
                "latitude": latitude,
                "longitude": longitude,
                "timezone": timezone,
                "temperature_unit": temperature_unit,
                "wind_speed_unit": wind_speed_unit,
                "forecast_days": forecast_days,
                "current": _CURRENT_VARS,
                "hourly": _HOURLY_VARS,
                "daily": _DAILY_VARS,
            },
        )
        response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise UpstreamTimeoutError() from exc
    except httpx.ConnectError as exc:
        raise UpstreamNetworkError() from exc
    except httpx.HTTPStatusError as exc:
        raise UpstreamServerError(status_code=exc.response.status_code) from exc

    return _map_forecast(
        response.json(),
        filter_date=filter_date,
        temperature_unit=temperature_unit,
        wind_speed_unit=wind_speed_unit,
    )
