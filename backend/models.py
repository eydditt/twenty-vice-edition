from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, Integer, JSON, SmallInteger, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


from backend.db_types import UTCDateTime


GAME_JSON = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), server_default=func.now())


class User(CreatedAt, Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(254))
    username: Mapped[str] = mapped_column(String(50))
    password_hash: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("uq_users_email_ci", func.casefold(email.collate("pg_unicode_fast")), unique=True).ddl_if(dialect="postgresql"),
        Index("uq_users_username_ci", func.casefold(username.collate("pg_unicode_fast")), unique=True).ddl_if(dialect="postgresql"),
        Index("uq_users_sqlite_email_ci", func.casefold(email), unique=True).ddl_if(dialect="sqlite"),
        Index("uq_users_sqlite_username_ci", username.collate("NOCASE"), unique=True).ddl_if(dialect="sqlite"),
    )


class Game(CreatedAt, Base):
    __tablename__ = "games"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", name="fk_games_user"))
    state: Mapped[dict[str, Any]] = mapped_column(GAME_JSON)
    status: Mapped[str] = mapped_column(String(7), server_default="playing")
    moves_used: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    campaign_mission: Mapped["CampaignMission | None"] = relationship(lazy="selectin")

    __table_args__ = (
        CheckConstraint("status IN ('playing', 'won', 'lost')", name="ck_games_status"),
        CheckConstraint("moves_used BETWEEN 0 AND 20", name="ck_games_moves_used"),
        CheckConstraint("jsonb_typeof(state) = 'object'", name="ck_games_state_object").ddl_if(dialect="postgresql"),
        CheckConstraint("json_type(state) = 'object'", name="ck_games_state_object").ddl_if(dialect="sqlite"),
        CheckConstraint("(status = 'playing') = (completed_at IS NULL)", name="ck_games_completed_at"),
        Index("ix_games_user_created", "user_id", "created_at"),
        Index("ix_games_status_completed", "status", "completed_at"),
        Index("uq_games_id_owner", "id", "user_id", unique=True),
    )


class LoginSession(CreatedAt, Base):
    __tablename__ = "sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", name="fk_sessions_user"))
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())

    __table_args__ = (
        CheckConstraint("token_digest ~ '^[0-9a-f]{64}$'", name="ck_sessions_token_digest").ddl_if(dialect="postgresql"),
        CheckConstraint("length(token_digest) = 64 AND token_digest NOT GLOB '*[^0-9a-f]*'", name="ck_sessions_token_digest").ddl_if(dialect="sqlite"),
        CheckConstraint("expires_at > created_at", name="ck_sessions_expires_at"),
        Index("ix_sessions_user_id", "user_id"),
        Index("ix_sessions_expires_at", "expires_at"),
    )


class PasswordReset(CreatedAt, Base):
    __tablename__ = "password_resets"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", name="fk_password_resets_user"))
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    __table_args__ = (
        CheckConstraint("token_digest ~ '^[0-9a-f]{64}$'", name="ck_password_resets_token_digest").ddl_if(dialect="postgresql"),
        CheckConstraint("length(token_digest) = 64 AND token_digest NOT GLOB '*[^0-9a-f]*'", name="ck_password_resets_token_digest").ddl_if(dialect="sqlite"),
        CheckConstraint("expires_at > created_at", name="ck_password_resets_expires_at"),
        Index("ix_password_resets_user_id", "user_id"),
        Index("ix_password_resets_expires_at", "expires_at"),
    )


class TurnSubmission(CreatedAt, Base):
    __tablename__ = "turn_submissions"

    game_id: Mapped[UUID] = mapped_column(ForeignKey("games.id", name="fk_turn_submissions_game"), primary_key=True)
    submission_id: Mapped[UUID] = mapped_column(primary_key=True)
    response: Mapped[dict[str, Any]] = mapped_column(GAME_JSON)

    __table_args__ = (
        CheckConstraint("jsonb_typeof(response) = 'object'", name="ck_turn_submissions_response_object").ddl_if(dialect="postgresql"),
        CheckConstraint("json_type(response) = 'object'", name="ck_turn_submissions_response_object").ddl_if(dialect="sqlite"),
    )


class AuthRateLimit(Base):
    __tablename__ = "auth_rate_limits"

    scope: Mapped[str] = mapped_column(String(32), primary_key=True)
    key_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    attempts: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class GameTurnReservation(Base):
    __tablename__ = "game_turn_reservations"

    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), primary_key=True,
    )
    submission_id: Mapped[UUID] = mapped_column(primary_key=True)
    request_digest: Mapped[str] = mapped_column(String(64))
    lease_id: Mapped[UUID | None]
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    expected_moves: Mapped[int] = mapped_column(SmallInteger)

    __table_args__ = (
        CheckConstraint("(lease_id IS NULL) = (expires_at IS NULL)", name="ck_turn_reservation_lease"),
        CheckConstraint("expected_moves BETWEEN 0 AND 19", name="ck_turn_reservation_moves"),
        Index("uq_turn_reservation_active_game", "game_id", unique=True, sqlite_where=text("lease_id IS NOT NULL"))
        .ddl_if(dialect="sqlite"),
    )


class CampaignRun(CreatedAt, Base):
    __tablename__ = "campaign_runs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", name="fk_campaign_runs_user"))
    run_number: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    revision: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    __table_args__ = (
        UniqueConstraint("user_id", "run_number", name="uq_campaign_runs_owner_number"),
        UniqueConstraint("id", "user_id", name="uq_campaign_runs_id_owner"),
        CheckConstraint("run_number >= 1 AND revision >= 0", name="ck_campaign_runs_sequence"),
    )


class CampaignMission(Base):
    __tablename__ = "campaign_missions"

    game_id: Mapped[UUID] = mapped_column(primary_key=True)
    run_id: Mapped[UUID]
    user_id: Mapped[UUID]
    level: Mapped[int] = mapped_column(SmallInteger)
    outcome: Mapped[str | None] = mapped_column(String(4))

    __table_args__ = (
        ForeignKeyConstraint(
            ["game_id", "user_id"], ["games.id", "games.user_id"], name="fk_campaign_missions_owned_game",
        ),
        ForeignKeyConstraint(
            ["run_id", "user_id"], ["campaign_runs.id", "campaign_runs.user_id"], name="fk_campaign_missions_owned_run",
        ),
        CheckConstraint("level BETWEEN 1 AND 10", name="ck_campaign_missions_level"),
        CheckConstraint("outcome IN ('won', 'lost')", name="ck_campaign_missions_outcome"),
        Index("ix_campaign_missions_run", "run_id"),
        Index(
            "uq_campaign_missions_active", "run_id", unique=True,
            postgresql_where=text("outcome IS NULL"), sqlite_where=text("outcome IS NULL"),
        ),
        Index(
            "uq_campaign_missions_completed_level", "run_id", "level", unique=True,
            postgresql_where=text("outcome = 'won'"), sqlite_where=text("outcome = 'won'"),
        ),
    )
