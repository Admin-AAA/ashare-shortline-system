import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

import pyarrow.compute as compute
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import URL

from app.services.minute_bar_history import ARCHIVE_ROOT
from scripts.archive_minute_kbars import BATCH_SIZE, TABLE, load_rows, read_archive


RESTORE_ROOT = Path(__file__).resolve().parents[2] / "output" / "minute-archive-restore"


def restore_day(day: date, archive_dir: Path, manifest_path: Path, restore_dir: Path) -> dict:
    trade_date = day.isoformat()
    source = archive_dir / f"{trade_date}.parquet"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = [entry for entry in manifest["files"] if entry["file"] == source.name]
    if len(entries) != 1:
        raise ValueError(f"{source.name} 在归档清单中应恰有一条记录")

    contents = source.read_bytes()
    checksum = hashlib.sha256(contents).hexdigest()
    if checksum != entries[0]["sha256"] or len(contents) != entries[0]["bytes"]:
        raise ValueError(f"{source.name} 的 SHA-256 或文件大小与归档清单不一致")

    expected = read_archive(source, trade_date, contents=contents).sort_by([("id", "ascending")])
    destination = restore_dir / f"{trade_date}.sqlite"
    if destination.is_symlink():
        raise ValueError(f"{destination} 必须是独立的恢复文件")
    restore_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(destination)))
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            TABLE.create(connection, checkfirst=True)
            before = connection.scalar(select(func.count()).select_from(TABLE))
            if before == 0:
                for batch in expected.to_batches(max_chunksize=BATCH_SIZE):
                    connection.execute(TABLE.insert(), batch.to_pylist())
            restored = load_rows(connection, select(TABLE).order_by(TABLE.c.id))
            if not restored.equals(expected):
                raise ValueError(f"{destination} 与归档的行数或字段值不一致")
    finally:
        engine.dispose()

    counts = compute.value_counts(restored["freq"]).to_pylist()
    return {
        "trade_date": trade_date,
        "archive_sha256": checksum,
        "database": str(destination),
        "rows_before": before,
        "rows_inserted": restored.num_rows - before,
        "rows_after": restored.num_rows,
        "frequency_counts": {row["values"]: row["counts"] for row in counts},
        "verified_fields": restored.column_names,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="恢复一个交易日的历史分钟线归档到独立 SQLite")
    parser.add_argument("--trade-date", required=True, type=date.fromisoformat)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--archive-dir", type=Path, default=ARCHIVE_ROOT)
    args = parser.parse_args()
    result = restore_day(args.trade_date, args.archive_dir, args.manifest, RESTORE_ROOT)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
