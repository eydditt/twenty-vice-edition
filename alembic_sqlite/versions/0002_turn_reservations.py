from alembic import op
import sqlalchemy as sa

revision = "sqlite_0002_turn_reservations"
down_revision = "sqlite_0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "game_turn_reservations",
        sa.Column("game_id", sa.Uuid(), sa.ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("submission_id", sa.Uuid(), primary_key=True),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("lease_id", sa.Uuid()),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("expected_moves", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("(lease_id IS NULL) = (expires_at IS NULL)", name="ck_turn_reservation_lease"),
        sa.CheckConstraint("expected_moves BETWEEN 0 AND 19", name="ck_turn_reservation_moves"),
    )
    op.create_index(
        "uq_turn_reservation_active_game", "game_turn_reservations", ["game_id"],
        unique=True, sqlite_where=sa.text("lease_id IS NOT NULL"),
    )


def downgrade() -> None:
    raise NotImplementedError("Removing reservations would discard submission identity history.")
