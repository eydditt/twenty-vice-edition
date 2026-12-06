from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def uuid_pk() -> sa.Column:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True)


def created_at() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def updated_at() -> sa.Column:
    return sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "users",
        uuid_pk(),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("username", sa.String(50), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        created_at(),
        updated_at(),
    )
    op.create_index("uq_users_email_ci", "users", [sa.text("casefold(email COLLATE pg_unicode_fast)")], unique=True)
    op.create_index("uq_users_username_ci", "users", [sa.text("casefold(username COLLATE pg_unicode_fast)")], unique=True)
    op.execute("""
        CREATE FUNCTION prevent_player_id_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Player ID is immutable' USING ERRCODE = 'check_violation';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER users_immutable_id
        BEFORE UPDATE OF id ON users
        FOR EACH ROW WHEN (OLD.id IS DISTINCT FROM NEW.id)
        EXECUTE FUNCTION prevent_player_id_change()
    """)

    op.create_table(
        "games",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("state", JSONB(), nullable=False),
        sa.Column("status", sa.String(7), server_default="playing", nullable=False),
        sa.Column("moves_used", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
        created_at(),
        updated_at(),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_games_user"),
        sa.CheckConstraint("status IN ('playing', 'won', 'lost')", name="ck_games_status"),
        sa.CheckConstraint("moves_used BETWEEN 0 AND 20", name="ck_games_moves_used"),
        sa.CheckConstraint("jsonb_typeof(state) = 'object'", name="ck_games_state_object"),
        sa.CheckConstraint("(status = 'playing') = (completed_at IS NULL)", name="ck_games_completed_at"),
    )
    op.create_index("ix_games_user_created", "games", ["user_id", "created_at"])
    op.create_index("ix_games_status_completed", "games", ["status", "completed_at"])

    op.create_table(
        "sessions",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
        created_at(),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_sessions_user"),
        sa.CheckConstraint("token_digest ~ '^[0-9a-f]{64}$'", name="ck_sessions_token_digest"),
        sa.CheckConstraint("expires_at > created_at", name="ck_sessions_expires_at"),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])

    op.create_table(
        "password_resets",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
        created_at(),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_password_resets_user"),
        sa.CheckConstraint("token_digest ~ '^[0-9a-f]{64}$'", name="ck_password_resets_token_digest"),
        sa.CheckConstraint("expires_at > created_at", name="ck_password_resets_expires_at"),
    )
    op.create_index("ix_password_resets_user_id", "password_resets", ["user_id"])
    op.create_index("ix_password_resets_expires_at", "password_resets", ["expires_at"])

    op.create_table(
        "turn_submissions",
        sa.Column("game_id", sa.Uuid(), primary_key=True),
        sa.Column("submission_id", sa.Uuid(), primary_key=True),
        sa.Column("response", JSONB(), nullable=False),
        created_at(),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name="fk_turn_submissions_game"),
        sa.CheckConstraint("jsonb_typeof(response) = 'object'", name="ck_turn_submissions_response_object"),
    )


def downgrade() -> None:
    raise NotImplementedError("The initial schema is preserved.")
