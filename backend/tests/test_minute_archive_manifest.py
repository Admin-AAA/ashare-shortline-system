import hashlib
import json
from datetime import date, datetime

import pyarrow as arrow
import pyarrow.parquet as parquet
import pytest

from scripts.archive_minute_kbars import SCHEMA
from scripts.minute_archive_manifest import create_manifest, main, verify_manifest
from scripts.restore_minute_archive import restore_day


def write_archive(archive_dir, day, frequency):
    path = archive_dir / f"{day}.parquet"
    row = {"id": 1, "code": "600000", "freq": frequency, "trade_date": day,
           "trade_time": f"{day} 10:30:00", "open": 9.75, "high": 10.0, "low": 9.5,
           "close": 9.875, "volume": 2400.0, "amount": 20_000.25,
           "created_at": datetime.fromisoformat(f"{day}T07:30:00")}
    parquet.write_table(arrow.Table.from_pylist([row], schema=SCHEMA), path)
    return path


@pytest.fixture
def archive(tmp_path):
    archive_dir = tmp_path / "archive"
    archive_dir.mkdir()
    first = write_archive(archive_dir, "2026-08-03", "5min")
    second = write_archive(archive_dir, "2026-08-04", "15min")
    return first, second, tmp_path / "manifest.json"


def test_manifest_creation_is_repeatable_and_works_with_restore(archive):
    first, second, target = archive
    created = create_manifest(first.parent, target)
    saved = target.read_bytes()
    first_entry = json.loads(saved)["files"][0]
    assert created == {"created": True, "files": 2, "bytes": first.stat().st_size + second.stat().st_size,
                       "counts": {"5min": 1, "15min": 1}}
    assert first_entry == {"file": first.name, "bytes": first.stat().st_size,
                           "sha256": hashlib.sha256(first.read_bytes()).hexdigest()}
    assert create_manifest(first.parent, target) == {**created, "created": False}
    assert target.read_bytes() == saved
    assert verify_manifest(first.parent, target)["ok"]
    restored = restore_day(date(2026, 8, 3), first.parent, target, target.parent / "restore")
    assert restored["rows_inserted"] == 1
    assert restored["frequency_counts"] == {"5min": 1}


def test_verify_reports_missing_extra_and_changed_files(archive, capsys):
    first, second, target = archive
    create_manifest(first.parent, target)
    saved = target.read_bytes()
    first.unlink()
    second.write_bytes(second.read_bytes()[:-1] + b"\x00")
    extra = write_archive(second.parent, "2026-08-05", "30min")

    status = main(["verify", "--archive-dir", str(second.parent), "--manifest", str(target)])

    assert status == 1
    assert json.loads(capsys.readouterr().out) == {
        "ok": False, "files": 2, "missing": [first.name], "extra": [extra.name],
        "changed": [second.name], "statistics_match": None,
    }
    assert target.read_bytes() == saved


def test_manifest_creation_refuses_to_replace_different_existing_file(archive):
    first, _, target = archive
    create_manifest(first.parent, target)
    saved = target.read_bytes()
    write_archive(first.parent, "2026-08-05", "30min")

    with pytest.raises(ValueError, match="已存在且内容不同"):
        create_manifest(first.parent, target)

    assert target.read_bytes() == saved
    assert not list(target.parent.glob(".minute-manifest-*"))


def test_verify_reports_manifest_statistics_mismatch(archive):
    first, _, target = archive
    create_manifest(first.parent, target)
    recorded = json.loads(target.read_bytes())
    recorded["counts"]["5min"] = 2
    target.write_text(json.dumps(recorded), encoding="utf-8")

    assert verify_manifest(first.parent, target) == {
        "ok": False, "files": 2, "missing": [], "extra": [], "changed": [], "statistics_match": False,
    }
