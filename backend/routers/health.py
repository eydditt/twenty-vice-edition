from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from backend.database import DATABASE_UNAVAILABLE, DatabaseSession
from backend.schemas import HealthError, HealthResponse
from backend.services.health import check_database

router = APIRouter()


@router.get("/health")
def health() -> HealthResponse:
    return HealthResponse()


@router.get("/health/db", responses={503: {"model": HealthError}})
def database_health(session: DatabaseSession) -> HealthResponse:
    try:
        check_database(session)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail=DATABASE_UNAVAILABLE) from None
    return HealthResponse()
