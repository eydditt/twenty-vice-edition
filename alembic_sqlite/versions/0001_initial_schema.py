from alembic import op
import sqlalchemy as sa

revision = "sqlite_0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def uuid_pk() -> sa.Column:
    return sa.Column("id", sa.Uuid(), primary_key=True)


def created_at() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def updated_at() -> sa.Column:
    return sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def immutable_id(table: str) -> None:
    op.execute(f"""
        CREATE TRIGGER {table}_immutable_id
        BEFORE UPDATE OF id ON {table}
        FOR EACH ROW WHEN OLD.id IS NOT NEW.id
        BEGIN
            SELECT RAISE(ABORT, 'UUID is immutable');
        END
    """)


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
    op.execute("CREATE UNIQUE INDEX uq_users_sqlite_email_ci ON users(casefold(email))")
    op.execute("CREATE UNIQUE INDEX uq_users_sqlite_username_ci ON users(username COLLATE NOCASE)")
    immutable_id("users")

    op.create_table(
        "games",
        uuid_pk(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("state", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(7), server_default="playing", nullable=False),
        sa.Column("moves_used", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
        created_at(),
        updated_at(),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_games_user"),
        sa.CheckConstraint("status IN ('playing', 'won', 'lost')", name="ck_games_status"),
        sa.CheckConstraint("moves_used BETWEEN 0 AND 20", name="ck_games_moves_used"),
        sa.CheckConstraint("json_type(state) = 'object'", name="ck_games_state_object"),
        sa.CheckConstraint("(status = 'playing') = (completed_at IS NULL)", name="ck_games_completed_at"),
    )
    immutable_id("games")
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
        sa.CheckConstraint("length(token_digest) = 64 AND token_digest NOT GLOB '*[^0-9a-f]*'", name="ck_sessions_token_digest"),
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
        sa.CheckConstraint("length(token_digest) = 64 AND token_digest NOT GLOB '*[^0-9a-f]*'", name="ck_password_resets_token_digest"),
        sa.CheckConstraint("expires_at > created_at", name="ck_password_resets_expires_at"),
    )
    op.create_index("ix_password_resets_user_id", "password_resets", ["user_id"])
    op.create_index("ix_password_resets_expires_at", "password_resets", ["expires_at"])

    op.create_table(
        "turn_submissions",
        sa.Column("game_id", sa.Uuid(), primary_key=True),
        sa.Column("submission_id", sa.Uuid(), primary_key=True),
        sa.Column("response", sa.JSON(), nullable=False),
        created_at(),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name="fk_turn_submissions_game"),
        sa.CheckConstraint("json_type(response) = 'object'", name="ck_turn_submissions_response_object"),
    )

    op.create_table(
        "auth_rate_limits",
        sa.Column("scope", sa.String(32), primary_key=True),
        sa.Column("key_digest", sa.String(64), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_auth_rate_limits_expires_at", "auth_rate_limits", ["expires_at"])



def downgrade() -> None:
    raise NotImplementedError("The initial schema is preserved.")
