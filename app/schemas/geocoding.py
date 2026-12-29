from pydantic import BaseModel


class LocationResult(BaseModel):
    id: int
    name: str
    display_name: str
    region: str | None
    country: str | None
    latitude: float
    longitude: float
    timezone: str | None

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": 2643743,
                "name": "London",
                "display_name": "London, England, United Kingdom",
                "region": "England",
                "country": "United Kingdom",
                "latitude": 51.50853,
                "longitude": -0.12574,
                "timezone": "Europe/London",
            }
        }
    }


class GeocodingResponse(BaseModel):
    results: list[LocationResult]

    model_config = {"json_schema_extra": {"example": {"results": []}}}
