from fastapi import APIRouter

from app.api.v1.routes import geocoding, health, weather, wmo

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(geocoding.router)
api_router.include_router(weather.router)
api_router.include_router(wmo.router)
