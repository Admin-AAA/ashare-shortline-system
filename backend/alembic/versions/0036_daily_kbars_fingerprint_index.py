"""daily_kbars 覆盖索引：kbar_cache 指纹查询不再回表。

kbar_cache.refresh_kbar_cache 每次刷新都对全表跑
`SELECT trade_date, COUNT(*), SUM(close/chip_cost_50/ma60/max_dd60/turnover_rate/rsi_6) FROM daily_kbars GROUP BY trade_date`。
现有 idx_kbars_td_ma5 (trade_date, ma5) 只覆盖两列，其余 6 个聚合列要回表，实测 23~26 秒（600 万行）。
新增 (trade_date + 这 6 列) 覆盖索引后，优化器可只扫索引、免回表。

- 建索引走 INPLACE, LOCK=NONE，期间允许读写；lock_wait_timeout=60 避免无限等表锁。
- 只对 MySQL 生效；SQLite（单测）由模型上的 Index 声明建索引。
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0036_daily_kbars_fingerprint_index"
down_revision = "0035_survey_visitors_text"
branch_labels = None
depends_on = None

TABLE = "daily_kbars"
INDEX = "ix_kbars_td_fp"
COLUMNS = "trade_date, close, chip_cost_50, ma60, max_dd60, turnover_rate, rsi_6"


def _has_index(bind) -> bool:
    return bool(bind.execute(sa.text(
        "SELECT COUNT(*) FROM information_schema.statistics "
        "WHERE table_schema = DATABASE() AND table_name = :t AND index_name = :i"
    ), {"t": TABLE, "i": INDEX}).scalar())


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "mysql":
        return
    op.execute("SET SESSION lock_wait_timeout = 60")
    if _has_index(bind):
        return
    op.execute(
        f"ALTER TABLE {TABLE} ADD INDEX {INDEX} ({COLUMNS}), ALGORITHM=INPLACE, LOCK=NONE"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "mysql":
        return
    if not _has_index(bind):
        return
    op.execute(f"ALTER TABLE {TABLE} DROP INDEX {INDEX}, ALGORITHM=INPLACE, LOCK=NONE")
