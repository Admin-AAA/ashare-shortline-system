import hashlib
import json
from datetime import date, datetime

import pyarrow as arrow
import pyarrow.parquet as parquet
import pytest

from app.services.minute_bar_history import ARCHIVED_FREQUENCIES
from scripts.archive_minute_kbars import SCHEMA
from scripts.restore_minute_archive import restore_day


DAY = date(2026, 8, 4)


@pytest.fixture
def archive(tmp_path):
    source = tmp_path / f"{DAY.isoformat()}.parquet"
    rows = [
        {"id": index, "code": "600000", "freq": freq, "trade_date": DAY.isoformat(),
         "trade_time": "2026-08-04 10:30:00", "open": 9.75, "high": 10.0, "low": 9.5,
         "close": 9.875, "volume": 2400.0 * index, "amount": 20_000.25,
         "created_at": datetime(2026, 8, 4, 7, 30, 0, 123456)}
        for index, freq in enumerate(ARCHIVED_FREQUENCIES, start=1)
    ]
    parquet.write_table(arrow.Table.from_pylist(rows[::-1], schema=SCHEMA), source)
    manifest = tmp_path / "manifest.json"
    write_manifest(source, manifest)
    return source, manifest, tmp_path / "restore"


def write_manifest(source, manifest):
    data = source.read_bytes()
    manifest.write_text(json.dumps({"files": [
        {"file": source.name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    ]}), encoding="utf-8")


def test_restore_all_fields_and_repeat_without_inserting(archive):
    source, manifest, destination = archive
    first = restore_day(DAY, source.parent, manifest, destination)
    assert first["rows_before"] == 0
    assert first["rows_inserted"] == first["rows_after"] == 4
    assert first["frequency_counts"] == dict.fromkeys(ARCHIVED_FREQUENCIES, 1)
    assert first["verified_fields"] == SCHEMA.names

    repeated = restore_day(DAY, source.parent, manifest, destination)
    assert repeated["rows_before"] == repeated["rows_after"] == 4
    assert repeated["rows_inserted"] == 0
    assert repeated["archive_sha256"] == first["archive_sha256"]


def test_restore_rejects_checksum_mismatch_before_creating_database(archive):
    source, manifest, destination = archive
    source.write_bytes(source.read_bytes() + b"\x00")

    with pytest.raises(ValueError, match="SHA-256"):
        restore_day(DAY, source.parent, manifest, destination)

    assert not destination.exists()


def test_restore_rejects_corruption_without_changing_existing_database(archive):
    source, manifest, destination = archive
    first = restore_day(DAY, source.parent, manifest, destination)
    database = destination / f"{DAY.isoformat()}.sqlite"
    original = database.read_bytes()
    original_archive = source.read_bytes()
    source.write_bytes(original_archive[:-1] + b"\x00")

    with pytest.raises(ValueError, match="SHA-256"):
        restore_day(DAY, source.parent, manifest, destination)

    assert database.read_bytes() == original
    source.write_bytes(original_archive)
    repeated = restore_day(DAY, source.parent, manifest, destination)
    assert repeated["rows_after"] == first["rows_after"]
    assert repeated["rows_inserted"] == 0


def test_restore_refuses_to_replace_database_with_different_rows(archive):
    source, manifest, destination = archive
    restore_day(DAY, source.parent, manifest, destination)
    database = destination / f"{DAY.isoformat()}.sqlite"
    original = database.read_bytes()
    rows = parquet.ParquetFile(source).read().to_pylist()
    rows[0]["close"] = 10.0
    parquet.write_table(arrow.Table.from_pylist(rows, schema=SCHEMA), source)
    write_manifest(source, manifest)

    with pytest.raises(ValueError, match="行数或字段值不一致"):
        restore_day(DAY, source.parent, manifest, destination)

    assert database.read_bytes() == original
