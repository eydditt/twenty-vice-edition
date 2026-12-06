from datetime import UTC, datetime, timedelta
import json
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.campaign_schemas import MissionResponse, StartMissionRequest
from backend.districts import DISTRICTS
from backend.game_schemas import CampaignGame, GameHistoryPage, GameMode, GameResponse, MoveAction
from backend.models import CampaignMission, Game, GameTurnReservation, TurnSubmission
from backend.security import digest_token
from backend.services import campaign
from backend.transactions import begin_write, is_sqlite
from twenty import llm, rules
from twenty.graph import GameState, build_graph

TURN_LEASE = timedelta(seconds=60)
AI_HOST_MESSAGE = "AI Host requires a working API key, available OpenAI credits, and an internet connection. Practice Mode works offline."


def require_ai_host() -> None:
    try:
        llm.require_ai_host()
    except llm.AIHostUnavailable:
        raise HTTPException(status_code=424, detail=AI_HOST_MESSAGE) from None


def snapshot(game: Game) -> GameState:
    state = game.state
    secret_id = state.get("secret_id")
    if (
        not isinstance(secret_id, str) or secret_id not in rules.BY_ID
        or state.get("used", game.moves_used) != game.moves_used
        or state.get("status", game.status) != game.status
    ):
        raise HTTPException(status_code=503, detail="Saved game state is unavailable.")
    return {
        "secret_id": secret_id,
        "used": game.moves_used,
        "status": game.status,
        "history": state.get("history", []),
        "hinted": state.get("hinted", False),
        "practice": state.get("practice", False),
    }


def public_game(game: Game) -> GameResponse:
    state = snapshot(game)
    secret = rules.BY_ID[state["secret_id"]]
    playing = game.status == "playing"
    hint_used = state["hinted"]
    mission = game.campaign_mission
    association = CampaignGame(
        campaign_id=mission.run_id, district_id=DISTRICTS[mission.level - 1].id, level=mission.level,
    ) if mission is not None else None
    try:
        return GameResponse.model_validate({
            "id": game.id,
            "category": secret["category"],
            "mode": "practice" if state["practice"] else "ai",
            "status": game.status,
            "moves_used": game.moves_used,
            "max_moves": rules.MAX_QUESTIONS,
            "remaining_moves": rules.MAX_QUESTIONS - game.moves_used,
            "hint_used": hint_used,
            "hint_available": playing and game.moves_used >= rules.HINT_AFTER and not hint_used,
            "history": state["history"],
            "created_at": game.created_at,
            "updated_at": game.updated_at,
            "completed_at": game.completed_at,
            "answer": None if playing else secret["name"],
            "campaign": association,
        })
    except ValidationError:
        raise HTTPException(status_code=503, detail="Saved game state is unavailable.") from None


def owned_game(db: Session, user_id: UUID, game_id: UUID, *, lock: bool = False) -> Game:
    query = select(Game).where(Game.id == game_id, Game.user_id == user_id).execution_options(populate_existing=True)
    game = db.scalar(query.with_for_update() if lock else query)
    if game is None:
        raise HTTPException(status_code=404, detail="Game not found.")
    return game


def player_games(user_id: UUID):
    return select(Game).where(Game.user_id == user_id).order_by(Game.created_at.desc(), Game.id.desc())


def latest_game(db: Session, user_id: UUID) -> GameResponse:
    game = db.scalar(player_games(user_id).limit(1))
    if game is None:
        raise HTTPException(status_code=404, detail="Game not found.")
    return public_game(game)


def game_history(db: Session, user_id: UUID, limit: int, offset: int) -> GameHistoryPage:
    games = list(db.scalars(player_games(user_id).offset(offset).limit(limit + 1)))
    return GameHistoryPage(
        items=[public_game(game) for game in games[:limit]],
        limit=limit, offset=offset, has_more=len(games) > limit,
    )


def new_game(db: Session, user_id: UUID, mode: GameMode) -> Game:
    if mode == "ai":
        require_ai_host()
    state: GameState = {
        "secret_id": rules.pick_secret(), "used": 0, "hinted": False,
        "history": [], "status": "playing", "practice": mode == "practice",
    }
    game = Game(user_id=user_id, state=dict(state), campaign_mission=None)
    if is_sqlite(db):
        game.created_at = game.updated_at = datetime.now(UTC)
    db.add(game)
    return game


def create_game(db: Session, user_id: UUID, mode: GameMode) -> GameResponse:
    game = new_game(db, user_id, mode)
    db.flush()
    result = public_game(game)
    db.commit()
    return result


def start_campaign_mission(db: Session, user_id: UUID, request: StartMissionRequest) -> MissionResponse:
    run, level, active = campaign.mission_target(db, user_id, request)
    if active is not None:
        game = owned_game(db, user_id, active)
    else:
        game = new_game(db, user_id, request.mode)
        game.campaign_mission = CampaignMission(run_id=run.id, level=level)
        run.updated_at = datetime.now(UTC)
        db.flush()
    result = MissionResponse(game=public_game(game), resumed=active is not None)
    db.commit()
    return result


class GameService:
    def __init__(self):
        self.graph = build_graph(None)

    def run_turn(self, state: GameState) -> dict:
        try:
            return self.graph.invoke(state)
        except llm.AIHostUnavailable:
            raise HTTPException(status_code=424, detail=AI_HOST_MESSAGE) from None

    def play(
        self, db: Session, user_id: UUID, game_id: UUID,
        submission_id: UUID, action: MoveAction, text: str | None = None,
    ) -> GameResponse:
        fingerprint = digest_token(json.dumps([action, text], separators=(",", ":")))
        turn = {"action": action, "text": text}
        if is_sqlite(db):
            return self.play_sqlite(db, user_id, game_id, submission_id, fingerprint, turn)
        game = owned_game(db, user_id, game_id, lock=True)
        previous = replay(db, game_id, submission_id, fingerprint)
        if previous is not None:
            return previous
        updated = self.run_turn(checked_turn(game, turn))
        result = save_turn(db, game, submission_id, fingerprint, updated)
        db.commit()
        return result

    def play_sqlite(
        self, db: Session, user_id: UUID, game_id: UUID, submission_id: UUID,
        fingerprint: str, turn: dict,
    ) -> GameResponse:
        lease = uuid4()
        try:
            begin_write(db)
            game = owned_game(db, user_id, game_id)
            previous = replay(db, game_id, submission_id, fingerprint)
            if previous is not None:
                return previous
            state = checked_turn(game, turn)
            reserve_turn(db, game, submission_id, fingerprint, lease)
            db.commit()
        finally:
            db.rollback()

        try:
            updated = self.run_turn(state)
        except HTTPException:
            release_turn(db, game_id, submission_id, lease)
            raise
        try:
            begin_write(db)
            game = owned_game(db, user_id, game_id)
            reservation = db.get(GameTurnReservation, (game_id, submission_id), populate_existing=True)
            if (
                reservation is None or reservation.lease_id != lease
                or reservation.expires_at is None or reservation.expires_at <= datetime.now(UTC)
                or game.moves_used != reservation.expected_moves or game.status != "playing"
            ):
                raise HTTPException(status_code=409, detail="This move expired before it could be saved.")
            result = save_turn(db, game, submission_id, fingerprint, updated)
            db.delete(reservation)
            db.commit()
            return result
        except SQLAlchemyError:
            db.rollback()
            release_turn(db, game_id, submission_id, lease)
            raise
        finally:
            db.rollback()


def match_submission(stored: str | None, fingerprint: str) -> None:
    if stored != fingerprint:
        raise HTTPException(status_code=409, detail="Submission ID was already used for a different move.")


def replay(db: Session, game_id: UUID, submission_id: UUID, fingerprint: str) -> GameResponse | None:
    previous = db.get(TurnSubmission, (game_id, submission_id))
    if previous is None:
        return None
    match_submission(previous.response.get("request_digest"), fingerprint)
    return GameResponse.model_validate(previous.response["game"])


def checked_turn(game: Game, turn: dict) -> GameState:
    state = snapshot(game)
    try:
        rules.check_move(dict(state), turn)
    except rules.BadMove as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    try:
        state["turn"] = rules.clean_move(turn)
    except rules.BadMove as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    if not state["practice"] and state["turn"]["action"] in ("ask", "hint"):
        require_ai_host()
    return state


def reserve_turn(db: Session, game: Game, submission_id: UUID, fingerprint: str, lease: UUID) -> None:
    reservation = db.get(GameTurnReservation, (game.id, submission_id), populate_existing=True)
    if reservation is not None:
        match_submission(reservation.request_digest, fingerprint)
    active = db.scalar(select(GameTurnReservation).where(
        GameTurnReservation.game_id == game.id, GameTurnReservation.lease_id.is_not(None),
    ).execution_options(populate_existing=True))
    now = datetime.now(UTC)
    if active is not None:
        if active.expires_at > now:
            if active.submission_id == submission_id:
                raise HTTPException(status_code=503, detail="This move is still being processed.")
            raise HTTPException(status_code=409, detail="Another move is still being processed.")
        active.lease_id = None
        active.expires_at = None
        db.flush()
    if reservation is None:
        reservation = GameTurnReservation(game_id=game.id, submission_id=submission_id, request_digest=fingerprint)
        db.add(reservation)
    reservation.lease_id = lease
    reservation.expires_at = now + TURN_LEASE
    reservation.expected_moves = game.moves_used


def release_turn(db: Session, game_id: UUID, submission_id: UUID, lease: UUID) -> None:
    try:
        db.execute(update(GameTurnReservation).where(
            GameTurnReservation.game_id == game_id, GameTurnReservation.submission_id == submission_id,
            GameTurnReservation.lease_id == lease,
        ).values(lease_id=None, expires_at=None))
        db.commit()
    except SQLAlchemyError:
        db.rollback()


def save_turn(
    db: Session, game: Game, submission_id: UUID, fingerprint: str, updated: GameState,
) -> GameResponse:
    updated.pop("turn", None)
    game.state = updated
    game.moves_used = updated["used"]
    game.status = updated["status"]
    game.updated_at = datetime.now(UTC)
    if game.status != "playing":
        game.completed_at = game.updated_at
        campaign.finish_mission(db, game)
    db.flush()
    result = public_game(game)
    db.add(TurnSubmission(
        game_id=game.id, submission_id=submission_id,
        response={"request_digest": fingerprint, "game": result.model_dump(mode="json")},
    ))
    return result
