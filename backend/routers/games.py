from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from backend.auth_dependencies import Authenticated, ProtectedWrite, protect_browser, require_json
from backend.database import DatabaseSession
from backend.game_schemas import (
    CreateGameRequest, GameHistoryPage, GameResponse, PageLimit, PageOffset, SubmissionRequest, TextSubmissionRequest,
)
from backend.services import gameplay

router = APIRouter(prefix="/games", tags=["Games"], dependencies=[Depends(protect_browser)])


def get_game_service(request: Request) -> gameplay.GameService:
    return request.app.state.game_service


Gameplay = Annotated[gameplay.GameService, Depends(get_game_service)]


@router.post("", status_code=201, dependencies=[Depends(require_json)])
def create_game(body: CreateGameRequest, auth: ProtectedWrite, db: DatabaseSession) -> GameResponse:
    return gameplay.create_game(db, auth.user.id, body.mode)


@router.get("/latest")
def get_latest(auth: Authenticated, db: DatabaseSession) -> GameResponse:
    return gameplay.latest_game(db, auth.user.id)


@router.get("/history")
def get_history(auth: Authenticated, db: DatabaseSession, limit: PageLimit = 20, offset: PageOffset = 0) -> GameHistoryPage:
    return gameplay.game_history(db, auth.user.id, limit, offset)


@router.get("/{id}")
def get_game(id: UUID, auth: Authenticated, db: DatabaseSession) -> GameResponse:
    return gameplay.public_game(gameplay.owned_game(db, auth.user.id, id))


@router.post("/{id}/ask", dependencies=[Depends(require_json)])
def ask(id: UUID, body: TextSubmissionRequest, auth: ProtectedWrite, db: DatabaseSession, service: Gameplay) -> GameResponse:
    return service.play(db, auth.user.id, id, body.submission_id, "ask", body.text)


@router.post("/{id}/guess", dependencies=[Depends(require_json)])
def guess(id: UUID, body: TextSubmissionRequest, auth: ProtectedWrite, db: DatabaseSession, service: Gameplay) -> GameResponse:
    return service.play(db, auth.user.id, id, body.submission_id, "guess", body.text)


@router.post("/{id}/hint", dependencies=[Depends(require_json)])
def hint(id: UUID, body: SubmissionRequest, auth: ProtectedWrite, db: DatabaseSession, service: Gameplay) -> GameResponse:
    return service.play(db, auth.user.id, id, body.submission_id, "hint")
