#!/usr/bin/env python3
"""Extract an explicit allowlist of files from an ISO9660 image."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from tools.scripts.iso9660_info import PVD_SECTOR, SECTOR_SIZE, parse_record, read_directory
except ModuleNotFoundError:
    from iso9660_info import PVD_SECTOR, SECTOR_SIZE, parse_record, read_directory


def clean(path: str) -> str:
    return "/".join(part.split(";", 1)[0] for part in path.replace("\\", "/").split("/"))


def iter_files(handle, root):
    stack = [("", root)]
    while stack:
        base, directory = stack.pop()
        for entry in read_directory(handle, directory):
            path = f"{base}/{entry.name}".lstrip("/")
            if entry.is_directory:
                stack.append((path, entry))
            else:
                yield path, entry


def extract(iso: Path, output: Path, wanted: list[str], overwrite: bool = False) -> dict[str, object]:
    keys = {clean(path).casefold(): clean(path) for path in wanted}
    found: dict[str, object] = {}
    with iso.open("rb") as stream:
        stream.seek(PVD_SECTOR * SECTOR_SIZE)
        root = parse_record(stream.read(SECTOR_SIZE), 156, PVD_SECTOR * SECTOR_SIZE)
        records = {clean(path).casefold(): record for path, record in iter_files(stream, root)
                   if clean(path).casefold() in keys}
        missing = sorted(set(keys) - set(records))
        if missing:
            raise ValueError(f"ISO paths not found: {missing}")
        for key, logical_path in keys.items():
            record = records[key]
            stream.seek(record.extent_lba * SECTOR_SIZE)
            payload = stream.read(record.data_length)
            if len(payload) != record.data_length:
                raise OSError(f"short ISO read: {logical_path}")
            destination = output.joinpath(*logical_path.split("/"))
            if destination.exists() and not overwrite:
                raise FileExistsError(f"output exists: {destination}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(payload)
            found[logical_path] = {"size": len(payload), "lba": record.extent_lba,
                                   "sha256": hashlib.sha256(payload).hexdigest().upper(),
                                   "output": str(destination)}
    return {"iso": str(iso), "iso_size": iso.stat().st_size, "files": found}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    report = extract(args.iso, args.output, args.paths, args.overwrite)
    if args.report.exists() and not args.overwrite:
        parser.error(f"report exists: {args.report} (use --overwrite)")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
