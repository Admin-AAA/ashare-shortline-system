from datetime import date
from pathlib import Path
from typing import Iterable

import pyarrow.parquet as parquet
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import PRODUCTION_DB_NAME, engine
from app.models.market import MinuteKbar

ARCHIVED_FREQUENCIES = ("5min", "15min", "30min", "60min")
ARCHIVE_ROOT = Path(__file__).resolve().parents[2] / "data" / "archive" / "minute_kbars"


def archive_path(trade_date: str) -> Path:
    date.fromisoformat(trade_date)
    if engine.url.database == PRODUCTION_DB_NAME:
        root = ARCHIVE_ROOT
    else:
        database = Path(str(engine.url.database or "memory")).name
        root = ARCHIVE_ROOT.parent / f"minute_kbars_{database}"
    return root / f"{trade_date}.parquet"


def archived_minute_rows(
    trade_date: str,
    columns: tuple[str, ...],
    *,
    codes: Iterable[str] | None = None,
    frequency: str | None = None,
) -> list[dict]:
    path = archive_path(trade_date)
    if not path.exists():
        return []
    filters = [("trade_date", "=", trade_date)]
    if codes is not None:
        filters.append(("code", "in", sorted(set(codes))))
    if frequency is not None:
        filters.append(("freq", "=", frequency))
    return parquet.read_table(path, columns=list(columns), filters=filters).to_pylist()


def minute_codes_by_date(
    db: Session, trade_dates: Iterable[str], *, codes: Iterable[str] | None = None,
) -> dict[str, set[str]]:
    dates = sorted(set(trade_dates))
    code_filter = None if codes is None else set(codes)
    result = {day: set() for day in dates}
    if not dates or code_filter == set():
        return result

    query = select(MinuteKbar.code).distinct()
    if code_filter is not None:
        query = query.where(MinuteKbar.code.in_(code_filter))

    for day, observed in result.items():
        observed.update(db.scalars(query.where(MinuteKbar.trade_date == day)).all())
        missing = None if code_filter is None else code_filter - observed
        if missing is None or missing:
            observed.update(row["code"] for row in archived_minute_rows(day, ("code",), codes=missing))
    return result
