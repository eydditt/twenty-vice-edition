from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.game_schemas import GameMode, GameResponse


class DistrictResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    level: int
    name: str
    description: str


class CampaignResponse(BaseModel):
    id: UUID
    name: str
    status: Literal["in_progress", "completed"]
    revision: int
    current_level: int | None
    current_district: DistrictResponse | None
    total_levels: int
    districts: list[DistrictResponse]
    completed_levels: list[int]
    unlocked_levels: list[int]
    completed_count: int
    active_mission_id: UUID | None
    active_mission_mode: GameMode | None
    completed_at: datetime | None
    completion_title: str | None


class StartMissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    campaign_id: UUID
    expected_revision: Annotated[int, Field(strict=True, ge=0, le=2_147_483_647)]
    mode: GameMode


class MissionResponse(BaseModel):
    game: GameResponse
    resumed: bool
