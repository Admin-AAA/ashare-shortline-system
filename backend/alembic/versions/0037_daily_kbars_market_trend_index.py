"""daily_kbars 覆盖索引（market_trend 等权均值聚合）。

查询（app/services/market_trend.py::_query_mean_returns）：
  SELECT trade_date, avg(least(greatest(pct_chg,-20),20)) AS avg, count(*)
  FROM daily_kbars
  WHERE trade_date BETWEEN :start AND :end AND amount > 0
  GROUP BY trade_date

(trade_date, amount, pct_chg) 覆盖：range 扫 trade_date、amount>0 在索引内过滤、avg(pct_chg) 免回表；
GROUP BY trade_date 已是索引前缀顺序。与 0036 同类做法（INPLACE/LOCK=NONE, lock_wait_timeout=60）。
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0037_daily_kbars_market_trend_index"
down_revision = "0036_daily_kbars_fingerprint_index"
branch_labels = None
depends_on = None

TABLE = "daily_kbars"
INDEX = "ix_kbars_td_amt_pct"
COLUMNS = "trade_date, amount, pct_chg"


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
