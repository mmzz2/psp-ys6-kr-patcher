#!/usr/bin/env python3
"""Compare two ISO9660 images by internal file content without modifying them."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    from tools.scripts.iso9660_info import DirectoryRecord, PVD_SECTOR, SECTOR_SIZE
except ModuleNotFoundError:
    from iso9660_info import DirectoryRecord, PVD_SECTOR, SECTOR_SIZE


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def parse_record(data: bytes, offset: int, base_byte_offset: int = 0) -> DirectoryRecord:
    length = data[offset]
    if length < 34 or offset + length > len(data):
        raise ValueError(f"잘못된 디렉터리 레코드: offset={offset}, length={length}")
    extent_lba = struct.unpack_from("<I", data, offset + 2)[0]
    data_length = struct.unpack_from("<I", data, offset + 10)[0]
    flags, name_length = data[offset + 25], data[offset + 32]
    raw_name = data[offset + 33:offset + 33 + name_length]
    if raw_name == b"\x00":
        name = "."
    elif raw_name == b"\x01":
        name = ".."
    else:
        try:
            name = raw_name.decode("ascii")
        except UnicodeDecodeError:
            name = raw_name.decode("cp932", errors="backslashreplace")
    return DirectoryRecord(name, extent_lba, data_length, bool(flags & 0x02), base_byte_offset + offset)


def read_directory(handle, record: DirectoryRecord) -> list[DirectoryRecord]:
    handle.seek(record.extent_lba * SECTOR_SIZE)
    data = handle.read(record.data_length)
    records: list[DirectoryRecord] = []
    offset = 0
    while offset < len(data):
        length = data[offset]
        if length == 0:
            offset = ((offset // SECTOR_SIZE) + 1) * SECTOR_SIZE
            continue
        child = parse_record(data, offset, record.extent_lba * SECTOR_SIZE)
        if child.name not in (".", ".."):
            records.append(child)
        offset += length
    return records


def root_record(handle):
    handle.seek(PVD_SECTOR * SECTOR_SIZE)
    pvd = handle.read(SECTOR_SIZE)
    if len(pvd) != SECTOR_SIZE or pvd[0] != 1 or pvd[1:6] != b"CD001":
        raise ValueError("ISO9660 PVD를 찾을 수 없습니다")
    return parse_record(pvd, 156, PVD_SECTOR * SECTOR_SIZE)


def catalog(path: Path) -> dict[str, dict[str, int | bool]]:
    result: dict[str, dict[str, int | bool]] = {}
    with path.open("rb") as handle:
        def walk(record, prefix: str) -> None:
            for child in read_directory(handle, record):
                name = child.name.split(";", 1)[0]
                internal = f"{prefix}/{name}" if prefix else name
                result[internal] = {
                    "extent_lba": child.extent_lba,
                    "size": child.data_length,
                    "is_directory": child.is_directory,
                }
                if child.is_directory:
                    walk(child, internal)
        walk(root_record(handle), "")
    return result


def read_entry(handle, entry: dict[str, int | bool]) -> bytes:
    handle.seek(int(entry["extent_lba"]) * SECTOR_SIZE)
    return handle.read(int(entry["size"]))


def compare(left: Path, right: Path) -> dict[str, object]:
    left_catalog, right_catalog = catalog(left), catalog(right)
    paths = sorted(set(left_catalog) | set(right_catalog))
    differences: list[dict[str, object]] = []
    equal_files = 0
    with left.open("rb") as left_handle, right.open("rb") as right_handle:
        for internal in paths:
            le, re = left_catalog.get(internal), right_catalog.get(internal)
            if le is None or re is None:
                differences.append({"path": internal, "kind": "missing", "left": le, "right": re})
                continue
            if bool(le["is_directory"]) or bool(re["is_directory"]):
                if bool(le["is_directory"]) != bool(re["is_directory"]):
                    differences.append({"path": internal, "kind": "type", "left": le, "right": re})
                continue
            left_data, right_data = read_entry(left_handle, le), read_entry(right_handle, re)
            if left_data == right_data:
                equal_files += 1
                continue
            differences.append({
                "path": internal,
                "kind": "content" if len(left_data) == len(right_data) else "size_and_content",
                "left": {**le, "sha256": digest(left_data)},
                "right": {**re, "sha256": digest(right_data)},
            })
    return {
        "left": {"path": str(left), "size": left.stat().st_size, "sha256": digest(left.read_bytes())},
        "right": {"path": str(right), "size": right.stat().st_size, "sha256": digest(right.read_bytes())},
        "left_entry_count": len(left_catalog),
        "right_entry_count": len(right_catalog),
        "equal_file_count": equal_files,
        "different_entry_count": len(differences),
        "differences": differences,
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        report = compare(args.left, args.right)
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text, encoding="utf-8")
        print(text, end="")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ISO 비교 실패: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
