from alembic import op
from alembic.util.exc import CommandError
import sqlalchemy as sa

revision = 'sqlite_0003_campaign'
down_revision = 'sqlite_0002_turn_reservations'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("uq_games_id_owner", "games", ["id", "user_id"], unique=True)
    op.create_table(
        "campaign_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", name="fk_campaign_runs_user"), nullable=False),
        sa.Column("run_number", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("revision", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("user_id", "run_number", name="uq_campaign_runs_owner_number"),
        sa.UniqueConstraint("id", "user_id", name="uq_campaign_runs_id_owner"),
        sa.CheckConstraint("run_number >= 1 AND revision >= 0", name="ck_campaign_runs_sequence"),
    )
    op.create_table(
        "campaign_missions",
        sa.Column("game_id", sa.Uuid(), primary_key=True),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("level", sa.SmallInteger(), nullable=False),
        sa.Column("outcome", sa.String(4)),
        sa.ForeignKeyConstraint(["game_id", "user_id"], ["games.id", "games.user_id"], name="fk_campaign_missions_owned_game"),
        sa.ForeignKeyConstraint(["run_id", "user_id"], ["campaign_runs.id", "campaign_runs.user_id"], name="fk_campaign_missions_owned_run"),
        sa.CheckConstraint("level BETWEEN 1 AND 10", name="ck_campaign_missions_level"),
        sa.CheckConstraint("outcome IN ('won', 'lost')", name="ck_campaign_missions_outcome"),
    )
    op.create_index("ix_campaign_missions_run", "campaign_missions", ["run_id"])
    active = sa.text("outcome IS NULL")
    completed = sa.text("outcome = 'won'")
    op.create_index(
        "uq_campaign_missions_active", "campaign_missions", ["run_id"], unique=True,
        postgresql_where=active, sqlite_where=active,
    )
    op.create_index(
        "uq_campaign_missions_completed_level", "campaign_missions", ["run_id", "level"], unique=True,
        postgresql_where=completed, sqlite_where=completed,
    )


def downgrade() -> None:
    if op.get_context().as_sql:
        raise CommandError("Campaign downgrade requires a live empty campaign schema.")
    if op.get_bind().dialect.name == "postgresql":
        op.execute("LOCK TABLE campaign_runs, campaign_missions IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().execute(sa.text("SELECT 1 FROM campaign_runs LIMIT 1")).scalar():
        raise CommandError("Campaign data exists. Restore a verified pre-campaign backup to roll back the schema.")
    op.drop_table("campaign_missions")
    op.drop_table("campaign_runs")
    op.drop_index("uq_games_id_owner", table_name="games")
