#!/usr/bin/env python3
"""Inspect and selectively extract Ys II Chronicles monde.ys2 archives."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

try:
    from tools.scripts.ys12_ys2_libre import crypt_payload
except ModuleNotFoundError:
    from ys12_ys2_libre import crypt_payload

MAGIC = b"YS2E"
HEADER_SIZE = 16
ENTRY_SIZE = 9


class MondeError(ValueError):
    pass


@dataclass(frozen=True)
class MondeEntry:
    index: int
    offset: int
    stored_size: int
    flag: int

    @property
    def data_offset(self) -> int:
        return self.offset


def parse_header(data: bytes) -> tuple[dict[str, object], list[MondeEntry]]:
    if len(data) < HEADER_SIZE:
        raise MondeError("header shorter than 16 bytes")
    magic, seed, reserved, count = struct.unpack_from("<4sIII", data)
    if magic != MAGIC:
        raise MondeError(f"invalid magic: {magic!r}")
    expected = HEADER_SIZE + count * ENTRY_SIZE
    if len(data) != expected:
        raise MondeError(f"header size mismatch: {len(data)} != {expected}")
    plain = crypt_payload(data[HEADER_SIZE:], seed, decrypt=True)
    entries = [MondeEntry(i, *struct.unpack_from("<IIB", plain, i * ENTRY_SIZE)) for i in range(count)]
    return ({"magic": "YS2E", "seed": seed, "seed_hex": f"0x{seed:08X}",
             "reserved": reserved, "entry_count": count, "header_size": expected}, entries)


def validate_archive(header_data: bytes, archive_size: int, entries: list[MondeEntry]) -> dict[str, object]:
    base = len(header_data)
    if not entries:
        raise MondeError("empty entry table")
    for i, entry in enumerate(entries):
        if entry.stored_size <= 0:
            raise MondeError(f"entry {i}: non-positive size")
        if i and entry.offset != entries[i - 1].offset + entries[i - 1].stored_size:
            raise MondeError(f"entry {i}: non-contiguous offset")
        if base + entry.offset + entry.stored_size > archive_size:
            raise MondeError(f"entry {i}: payload exceeds archive")
    payload_size = entries[-1].offset + entries[-1].stored_size
    if base + payload_size != archive_size:
        raise MondeError(f"archive size mismatch: {base + payload_size} != {archive_size}")
    return {"data_base": base, "payload_size": payload_size, "archive_size": archive_size,
            "contiguous": True, "flags": {str(flag): sum(e.flag == flag for e in entries)
                                             for flag in sorted({e.flag for e in entries})}}


def read_entry(archive: Path, header_size: int, entry: MondeEntry) -> bytes:
    with archive.open("rb") as stream:
        stream.seek(header_size + entry.offset)
        data = stream.read(entry.stored_size)
    if len(data) != entry.stored_size:
        raise MondeError(f"entry {entry.index}: short read")
    return data


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("header", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--index-output", type=Path)
    parser.add_argument("--extract", type=int)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    header_data = args.header.read_bytes()
    header, entries = parse_header(header_data)
    result: dict[str, object] = {"header": header}
    if args.archive:
        result["validation"] = validate_archive(header_data, args.archive.stat().st_size, entries)
        with args.archive.open("rb") as stream:
            embedded_header = stream.read(len(header_data))
        if embedded_header != header_data:
            raise MondeError("archive's embedded header differs from the supplied header")
        result["validation"]["embedded_header_matches"] = True
        result["archive_sha256"] = hashlib.sha256(args.archive.read_bytes()).hexdigest().upper()
    records = []
    for entry in entries:
        record = asdict(entry)
        record.update(offset_hex=f"0x{entry.offset:X}", absolute_offset=len(header_data) + entry.offset,
                      absolute_offset_hex=f"0x{len(header_data) + entry.offset:X}",
                      stored_size_hex=f"0x{entry.stored_size:X}")
        records.append(record)
    result["entries"] = records
    if args.index_output:
        if args.index_output.exists() and not args.overwrite:
            parser.error(f"output exists: {args.index_output} (use --overwrite)")
        args.index_output.parent.mkdir(parents=True, exist_ok=True)
        args.index_output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.extract is not None:
        if not args.archive or not args.output:
            parser.error("--extract requires --archive and --output")
        if not 0 <= args.extract < len(entries):
            parser.error(f"entry index out of range: {args.extract}")
        if args.output.exists() and not args.overwrite:
            parser.error(f"output exists: {args.output} (use --overwrite)")
        payload = read_entry(args.archive, len(header_data), entries[args.extract])
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(payload)
        result["extracted"] = {"index": args.extract, "output": str(args.output), "size": len(payload),
                               "sha256": hashlib.sha256(payload).hexdigest().upper()}
    print(json.dumps(result if not (args.index_output or args.extract is not None)
                     else {k: v for k, v in result.items() if k != "entries"},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
