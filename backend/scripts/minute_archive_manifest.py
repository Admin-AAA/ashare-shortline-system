import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

import pyarrow.compute as compute

from app.services.minute_bar_history import ARCHIVE_ROOT
from scripts.archive_minute_kbars import read_archive


def scan_archive(archive_dir: Path, expected_files: dict | None = None) -> dict:
    files = []
    counts = Counter()
    for path in sorted(archive_dir.iterdir()):
        if path.suffix != ".parquet" or not path.is_file():
            continue
        contents = path.read_bytes()
        entry = {"file": path.name, "bytes": len(contents), "sha256": hashlib.sha256(contents).hexdigest()}
        files.append(entry)
        if expected_files is not None and expected_files.get(path.name) != entry:
            continue
        day = date.fromisoformat(path.stem).isoformat()
        if path.stem != day:
            raise ValueError(f"{path.name} 应使用 YYYY-MM-DD.parquet 文件名")
        table = read_archive(path, day, contents=contents)
        counts.update({row["values"]: row["counts"] for row in compute.value_counts(table["freq"]).to_pylist()})
    return {"files": files, "bytes": sum(entry["bytes"] for entry in files), "counts": dict(counts)}


def create_manifest(archive_dir: Path, path: Path) -> dict:
    manifest = scan_archive(archive_dir)
    if not manifest["files"]:
        raise ValueError(f"{archive_dir} 没有可生成清单的 Parquet 文件")
    path.parent.mkdir(parents=True, exist_ok=True)
    created = True
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".minute-manifest-") as staged:
        json.dump(manifest, staged, ensure_ascii=False, indent=2, sort_keys=True)
        staged.write("\n")
        staged.flush()
        os.fsync(staged.fileno())
        try:
            os.link(staged.name, path)
        except FileExistsError as exc:
            if json.loads(path.read_text(encoding="utf-8")) != manifest:
                raise ValueError(f"{path} 已存在且内容不同") from exc
            created = False
        else:
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    return {"created": created, "files": len(manifest["files"]), "bytes": manifest["bytes"], "counts": manifest["counts"]}


def verify_manifest(archive_dir: Path, path: Path) -> dict:
    expected = json.loads(path.read_text(encoding="utf-8"))
    expected_files = {entry["file"]: entry for entry in expected["files"]}
    if not expected_files or len(expected_files) != len(expected["files"]):
        raise ValueError(f"{path} 的文件清单为空或包含重复文件名")
    scanned = scan_archive(archive_dir, expected_files)
    actual_files = {entry["file"]: entry for entry in scanned["files"]}
    missing = sorted(expected_files.keys() - actual_files.keys())
    extra = sorted(actual_files.keys() - expected_files.keys())
    changed = sorted(
        name for name in actual_files.keys() & expected_files.keys() if actual_files[name] != expected_files[name]
    )
    statistics_match = None
    if not (missing or extra or changed):
        statistics_match = scanned["counts"] == expected["counts"] and scanned["bytes"] == expected["bytes"]
    return {
        "ok": statistics_match is True,
        "files": len(actual_files),
        "missing": missing,
        "extra": extra,
        "changed": changed,
        "statistics_match": statistics_match,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成或核验历史分钟线归档的 SHA-256 清单")
    parser.add_argument("mode", choices=("create", "verify"))
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--archive-dir", type=Path, default=ARCHIVE_ROOT)
    args = parser.parse_args(argv)
    if args.mode == "create":
        result = create_manifest(args.archive_dir, args.manifest)
    else:
        result = verify_manifest(args.archive_dir, args.manifest)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
