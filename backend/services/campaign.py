from datetime import datetime
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.campaign_schemas import CampaignResponse, DistrictResponse, StartMissionRequest
from backend.districts import CAMPAIGN_NAME, COMPLETION_TITLE, DISTRICTS
from backend.models import CampaignMission, CampaignRun, Game
from backend.transactions import begin_write, is_sqlite


def latest_run_id(user_id: UUID):
    return (
        select(CampaignRun.id).where(CampaignRun.user_id == user_id)
        .order_by(CampaignRun.run_number.desc()).limit(1).scalar_subquery()
    )


def campaign_view(db: Session, user_id: UUID) -> CampaignResponse | None:
    rows = db.execute(select(
        CampaignRun, CampaignMission, Game.state["practice"].as_boolean(),
    ).outerjoin(
        CampaignMission, and_(
            CampaignMission.run_id == CampaignRun.id,
            CampaignMission.outcome.is_(None) | (CampaignMission.outcome == "won"),
        ),
    ).outerjoin(
        Game, Game.id == CampaignMission.game_id,
    ).where(CampaignRun.id == latest_run_id(user_id)).order_by(CampaignMission.level)).all()
    if not rows:
        return None
    run = rows[0][0]
    completed = [mission.level for _, mission, _ in rows if mission is not None and mission.outcome == "won"]
    active = next(((mission, practice) for _, mission, practice in rows if mission is not None and mission.outcome is None), None)
    level = current_level(completed, completed_at=run.completed_at)
    districts = [DistrictResponse.model_validate(district) for district in DISTRICTS]
    return CampaignResponse(
        id=run.id, name=CAMPAIGN_NAME, status="completed" if level is None else "in_progress",
        revision=run.revision, current_level=level, current_district=districts[level - 1] if level else None,
        total_levels=len(districts), districts=districts, completed_levels=completed,
        unlocked_levels=list(range(1, (level or len(districts)) + 1)), completed_count=len(completed),
        active_mission_id=active[0].game_id if active else None,
        active_mission_mode=("practice" if active[1] else "ai") if active else None,
        completed_at=run.completed_at, completion_title=COMPLETION_TITLE if level is None else None,
    )


def get_campaign(db: Session, user_id: UUID) -> CampaignResponse:
    view = campaign_view(db, user_id)
    if view is None:
        begin_write(db)
        insert = sqlite_insert if is_sqlite(db) else postgres_insert
        db.execute(insert(CampaignRun).values(id=uuid4(), user_id=user_id, run_number=1).on_conflict_do_nothing(
            index_elements=[CampaignRun.user_id, CampaignRun.run_number],
        ))
        db.commit()
        view = campaign_view(db, user_id)
    if view is None:
        raise HTTPException(status_code=503, detail="Campaign state is unavailable.")
    return view


def current_level(wins: list[int], *, completed_at: datetime | None) -> int | None:
    complete = len(wins) == len(DISTRICTS)
    if wins != list(range(1, len(wins) + 1)) or complete != (completed_at is not None):
        raise HTTPException(status_code=503, detail="Campaign progress is unavailable.")
    return None if complete else len(wins) + 1


def run_level(db: Session, run: CampaignRun) -> int | None:
    wins = list(db.scalars(select(CampaignMission.level).where(
        CampaignMission.run_id == run.id, CampaignMission.outcome == "won",
    ).order_by(CampaignMission.level)))
    return current_level(wins, completed_at=run.completed_at)


def mission_target(db: Session, user_id: UUID, request: StartMissionRequest) -> tuple[CampaignRun, int, UUID | None]:
    begin_write(db)
    run = db.scalar(select(CampaignRun).where(CampaignRun.id == latest_run_id(user_id)).with_for_update())
    if run is None or run.id != request.campaign_id:
        raise HTTPException(status_code=409, detail="Refresh your campaign before starting a mission.")
    if run.completed_at is not None:
        raise HTTPException(status_code=409, detail="The campaign is complete.")
    if run.revision != request.expected_revision:
        raise HTTPException(status_code=409, detail="Campaign progress changed. Refresh and try again.")
    level = run_level(db, run)
    active = db.scalar(select(CampaignMission).where(
        CampaignMission.run_id == run.id, CampaignMission.outcome.is_(None),
    ))
    if level is None or (active is not None and active.level != level):
        raise HTTPException(status_code=503, detail="Campaign progress is unavailable.")
    return run, level, active.game_id if active else None


def finish_mission(db: Session, game: Game) -> None:
    mission = game.campaign_mission
    if mission is None:
        return
    run = db.scalar(select(CampaignRun).where(
        CampaignRun.id == mission.run_id, CampaignRun.user_id == game.user_id,
    ).with_for_update())
    if run is None or mission.outcome is not None or mission.level != run_level(db, run):
        raise HTTPException(status_code=409, detail="This campaign mission can no longer advance.")
    mission.outcome = game.status
    run.revision += 1
    run.updated_at = game.updated_at
    if game.status == "won" and mission.level == len(DISTRICTS):
        run.completed_at = game.completed_at
