from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from backend.game_schemas import LeaderboardEntry, LeaderboardPage, PlayerStats
from backend.models import Game, User


def result_fields(completed: int, wins: int, average: Decimal | float | None, best: int | None):
    return {
        "completed_games": completed,
        "wins": wins,
        "losses": completed - wins,
        "win_rate": round(100 * wins / completed, 2) if completed else 0.0,
        "average_winning_moves": float(round(Decimal(str(average)), 2)) if average is not None else None,
        "best_win_moves": best,
    }


def player_stats(db: Session, user_id: UUID) -> PlayerStats:
    won = Game.status == "won"
    total, completed, wins, average, best = db.execute(select(
        func.count(),
        func.count().filter(Game.status.in_(("won", "lost"))),
        func.count().filter(won),
        func.avg(Game.moves_used).filter(won),
        func.min(Game.moves_used).filter(won),
    ).where(Game.user_id == user_id)).one()
    return PlayerStats(
        total_games_started=total, unfinished_games=total - completed,
        **result_fields(completed, wins, average, best),
    )


def leaderboard(db: Session, user_id: UUID, limit: int, offset: int) -> LeaderboardPage:
    won = Game.status == "won"
    totals = select(
        Game.user_id.label("player_id"),
        func.count().label("completed"),
        func.count().filter(won).label("wins"),
        func.avg(Game.moves_used).filter(won).label("average"),
        func.min(Game.moves_used).filter(won).label("best"),
    ).where(Game.status.in_(("won", "lost"))).group_by(Game.user_id).subquery()
    ranked = select(
        func.row_number().over(order_by=(
            totals.c.wins.desc(), totals.c.average.asc().nulls_last(), totals.c.player_id.asc(),
        )).label("rank"),
        totals, User.username,
    ).join(User, User.id == totals.c.player_id).subquery()
    rows = db.execute(select(ranked).where(or_(
        and_(ranked.c.rank > offset, ranked.c.rank <= offset + limit + 1),
        ranked.c.player_id == user_id,
    )).order_by(ranked.c.rank))

    items = []
    player_rank = None
    has_more = False
    for row in rows:
        if row.player_id == user_id:
            player_rank = row.rank
        if row.rank == offset + limit + 1:
            has_more = True
        if offset < row.rank <= offset + limit:
            items.append(LeaderboardEntry(
                rank=row.rank, player_id=row.player_id, username=row.username,
                **result_fields(row.completed, row.wins, row.average, row.best),
            ))
    return LeaderboardPage(items=items, limit=limit, offset=offset, has_more=has_more, player_rank=player_rank)
