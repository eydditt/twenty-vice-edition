from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class HealthError(BaseModel):
    detail: Literal["Database unavailable."] = "Database unavailable."
