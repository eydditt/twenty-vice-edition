from fastapi import APIRouter

from backend.auth_dependencies import Authenticated
from backend.database import DatabaseSession
from backend.game_schemas import LeaderboardPage, PageLimit, PageOffset
from backend.services import statistics

router = APIRouter(tags=["Leaderboard"])


@router.get("/leaderboard")
def get_leaderboard(
    auth: Authenticated, db: DatabaseSession, limit: PageLimit = 20, offset: PageOffset = 0,
) -> LeaderboardPage:
    return statistics.leaderboard(db, auth.user.id, limit, offset)
