from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

GameMode = Literal["practice", "ai"]
GameStatus = Literal["playing", "won", "lost"]
MoveAction = Literal["ask", "guess", "hint"]
PageLimit = Annotated[int, Query(ge=1, le=50)]
PageOffset = Annotated[int, Query(ge=0, le=2_147_483_647)]


class CreateGameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: GameMode = "practice"


class SubmissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_id: UUID


class TextSubmissionRequest(SubmissionRequest):
    text: str


class HistoryLine(BaseModel):
    who: Literal["you", "host"]
    text: str


class CampaignGame(BaseModel):
    campaign_id: UUID
    district_id: str
    level: int


class GameResponse(BaseModel):
    id: UUID
    category: str
    mode: GameMode
    status: GameStatus
    moves_used: int
    max_moves: int
    remaining_moves: int
    hint_used: bool
    hint_available: bool
    history: list[HistoryLine]
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    answer: str | None
    campaign: CampaignGame | None = Field(default=None, exclude_if=lambda value: value is None)


class GameHistoryPage(BaseModel):
    items: list[GameResponse]
    limit: int
    offset: int
    has_more: bool


class CompletedStats(BaseModel):
    completed_games: int
    wins: int
    losses: int
    win_rate: float
    average_winning_moves: float | None
    best_win_moves: int | None


class PlayerStats(CompletedStats):
    total_games_started: int
    unfinished_games: int


class LeaderboardEntry(CompletedStats):
    rank: int
    player_id: UUID
    username: str


class LeaderboardPage(BaseModel):
    items: list[LeaderboardEntry]
    limit: int
    offset: int
    has_more: bool
    player_rank: int | None
