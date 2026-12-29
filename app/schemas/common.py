from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    version: str

    model_config = {"json_schema_extra": {"example": {"status": "ok", "version": "0.1.0"}}}


class ErrorResponse(BaseModel):
    detail: str

    model_config = {"json_schema_extra": {"example": {"detail": "An error occurred"}}}
