import sqlalchemy as sa
from alembic import op


revision = "0038_live_strategy_pauses"
down_revision = "0037_daily_kbars_market_trend_index"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("live_strategy_pauses"):
        return
    op.create_table(
        "live_strategy_pauses",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("strategy_id", sa.String(80), nullable=False),
        sa.Column("trigger_month", sa.String(7), nullable=False),
        sa.Column("paused_from", sa.String(10), nullable=False),
        sa.Column("paused_at", sa.DateTime(), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("resumed_from", sa.String(10)),
        sa.Column("resumed_at", sa.DateTime()),
        sa.Column("resume_reason", sa.Text()),
        sa.UniqueConstraint("strategy_id", "trigger_month", name="uq_live_strategy_pause_month"),
    )


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("live_strategy_pauses"):
        op.drop_table("live_strategy_pauses")
