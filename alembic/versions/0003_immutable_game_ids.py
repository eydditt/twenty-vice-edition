from alembic import op

revision = "0003_immutable_game_ids"
down_revision = "0002_auth_rate_limits"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION prevent_game_id_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Game ID is immutable' USING ERRCODE = 'check_violation';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER games_immutable_id
        BEFORE UPDATE OF id ON games
        FOR EACH ROW WHEN (OLD.id IS DISTINCT FROM NEW.id)
        EXECUTE FUNCTION prevent_game_id_change()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER games_immutable_id ON games")
    op.execute("DROP FUNCTION prevent_game_id_change()")
