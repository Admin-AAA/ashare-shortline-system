from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

import pyarrow as arrow
import pyarrow.compute as compute
import pyarrow.parquet as parquet
from sqlalchemy import delete, select, text

from app.db.session import engine
from app.models.market import MinuteKbar
from app.services.minute_bar_history import ARCHIVED_FREQUENCIES, archive_path


TABLE = MinuteKbar.__table__
SCHEMA = arrow.schema([
    ("id", arrow.int64()),
    ("code", arrow.string()), ("freq", arrow.string()),
    ("trade_date", arrow.string()), ("trade_time", arrow.string()),
    ("open", arrow.float64()), ("high", arrow.float64()),
    ("low", arrow.float64()), ("close", arrow.float64()),
    ("volume", arrow.float64()), ("amount", arrow.float64()),
    ("created_at", arrow.timestamp("us")),
])
STAGING = Path(__file__).resolve().parents[2] / "output" / "minute-archive-staging"
BATCH_SIZE = 5000


def date_query(day: str):
    return select(TABLE).where(TABLE.c.trade_date == day, TABLE.c.freq.in_(ARCHIVED_FREQUENCIES)).order_by(TABLE.c.id)


def load_rows(connection, query) -> arrow.Table:
    return arrow.Table.from_pylist([dict(row) for row in connection.execute(query).mappings()], schema=SCHEMA)


def read_archive(path: Path, day: str, *, contents: bytes | None = None) -> arrow.Table:
    source = path if contents is None else arrow.BufferReader(contents)
    archived = parquet.ParquetFile(source).read()
    if archived.schema != SCHEMA or archived.num_rows == 0:
        raise ValueError(f"{path}: 归档结构或行数异常")
    if set(compute.unique(archived["trade_date"]).to_pylist()) != {day}:
        raise ValueError(f"{path}: 归档日期与文件名不一致")
    if not set(compute.unique(archived["freq"]).to_pylist()).issubset(ARCHIVED_FREQUENCIES):
        raise ValueError(f"{path}: 归档包含其他分钟频率")
    if len(compute.unique(archived["id"])) != archived.num_rows:
        raise ValueError(f"{path}: 归档存在重复记录 ID")
    return archived


def verify_rows(live: arrow.Table, archived: arrow.Table, day: str) -> None:
    matching = archived.filter(compute.is_in(archived["id"], value_set=live["id"].combine_chunks()))
    if not live.equals(matching):
        raise ValueError(f"{day}: MySQL 记录与 Parquet 归档不一致")


def export_day(day: str) -> int:
    path = archive_path(day)
    with engine.connect() as connection:
        live = load_rows(connection, date_query(day))
    if path.exists():
        archived = read_archive(path, day)
        verify_rows(live, archived, day)
        return archived.num_rows
    if not live.num_rows:
        return 0

    STAGING.mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=STAGING, suffix=".parquet", delete=False) as handle:
        staged_path = Path(handle.name)
    try:
        parquet.write_table(live, staged_path, compression="zstd")
        archived = read_archive(staged_path, day)
        if not archived.equals(live):
            raise ValueError(f"{day}: Parquet 写入后逐行核验失败")
        with staged_path.open("rb") as handle:
            os.fsync(handle.fileno())
        staged_path.replace(path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        staged_path.unlink(missing_ok=True)
    return archived.num_rows


def delete_day(day: str) -> int:
    path = archive_path(day)
    with engine.connect() as connection:
        live = load_rows(connection, date_query(day))
    if not live.num_rows:
        return 0
    archived = read_archive(path, day)
    verify_rows(live, archived, day)

    removed = 0
    for offset in range(0, live.num_rows, BATCH_SIZE):
        batch = live.slice(offset, BATCH_SIZE)
        ids = batch["id"].to_pylist()
        where = TABLE.c.id.in_(ids)
        with engine.begin() as connection:
            locked = load_rows(connection, select(TABLE).where(where).order_by(TABLE.c.id).with_for_update())
            if not locked.equals(batch):
                raise ValueError(f"{day}: 清理前 MySQL 记录发生变化")
            count = connection.execute(delete(TABLE).where(where)).rowcount
            if count != batch.num_rows:
                raise RuntimeError(f"{day}: 删除行数与已核验的批次不一致")
            removed += count
    return removed


def list_trade_dates() -> list[str]:
    with engine.connect() as connection:
        return list(connection.scalars(select(TABLE.c.trade_date).distinct().order_by(TABLE.c.trade_date)))


def optimize_table() -> None:
    with engine.connect() as connection:
        remaining = connection.scalar(select(TABLE.c.id).where(TABLE.c.freq.in_(ARCHIVED_FREQUENCIES)).limit(1))
        if remaining is not None:
            raise RuntimeError("仍有待归档的分钟线记录")
        messages = connection.execute(text("OPTIMIZE TABLE minute_kbars")).all()
    for message in messages:
        print(tuple(message), flush=True)
    if any(row[2] == "error" for row in messages) or not any(row[2:] == ("status", "OK") for row in messages):
        raise RuntimeError("OPTIMIZE TABLE minute_kbars 失败")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("export", "delete"))
    parser.add_argument("--trade-date", action="append", help="仅处理指定交易日，可重复传入")
    parser.add_argument("--optimize", action="store_true", help="所有目标频率清理后重建表")
    args = parser.parse_args()
    if args.optimize and (args.operation != "delete" or args.trade_date):
        parser.error("--optimize 需要全量 delete")

    task = export_day if args.operation == "export" else delete_day
    dates = args.trade_date or list_trade_dates()
    lock = text("SELECT GET_LOCK(CONCAT(DATABASE(), :suffix), 0)")
    lock_params = {"suffix": ":minute_bar_archive"}
    with engine.connect() as guard:
        if guard.scalar(lock, lock_params) != 1:
            raise RuntimeError("分钟线归档任务正在运行")
        try:
            totals: Counter[str] = Counter()
            for day in sorted(set(dates)):
                rows = task(day)
                if rows:
                    totals[day] = rows
                    print(json.dumps({"trade_date": day, "rows": rows}), flush=True)
            print(json.dumps({"operation": args.operation, "rows": sum(totals.values()), "days": len(totals)}), flush=True)
            if args.optimize:
                optimize_table()
        finally:
            guard.execute(text("SELECT RELEASE_LOCK(CONCAT(DATABASE(), :suffix))"), lock_params)


if __name__ == "__main__":
    main()
