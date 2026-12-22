#!/usr/bin/env python3
"""Verify the Ys II PSP double-byte font resources in monde.ys2."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

try:
    from tools.scripts.ys12_ys2_monde import parse_header, read_entry
except ModuleNotFoundError:
    from ys12_ys2_monde import parse_header, read_entry


DATA_LIST_OFFSET = 0x420
DATA_LIST_RECORD_SIZE = 16
DATA_LIST_RECORD_COUNT = 1169


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def parse_data_list(data: bytes) -> list[dict[str, object]]:
    required = DATA_LIST_OFFSET + DATA_LIST_RECORD_COUNT * DATA_LIST_RECORD_SIZE
    if len(data) < required:
        raise ValueError(f"data.lst is too short: {len(data)} < {required}")
    records = []
    for index in range(DATA_LIST_RECORD_COUNT):
        offset = DATA_LIST_OFFSET + index * DATA_LIST_RECORD_SIZE
        name = data[offset:offset + 8].split(b"\0", 1)[0].decode("ascii", errors="replace")
        stored_size, metadata = struct.unpack_from("<II", data, offset + 8)
        records.append({"index": index, "name": name, "stored_size": stored_size,
                        "stored_size_hex": f"0x{stored_size:X}", "metadata": metadata,
                        "metadata_hex": f"0x{metadata:X}"})
    return records


def wrapper_info(data: bytes) -> dict[str, object]:
    if len(data) < 8:
        raise ValueError("resource wrapper is shorter than 8 bytes")
    marker, unpacked_size = struct.unpack_from("<II", data)
    return {"marker": marker, "marker_hex": f"0x{marker:X}",
            "unpacked_size": unpacked_size, "unpacked_size_hex": f"0x{unpacked_size:X}",
            "stored_size": len(data), "stored_size_hex": f"0x{len(data):X}",
            "sha256": sha256(data)}


def identify_name(records: list[dict[str, object]], stored_size: int) -> tuple[dict[str, object], int]:
    matches = [record for record in records if record["stored_size"] == stored_size]
    if len(matches) != 1:
        raise ValueError(f"stored size 0x{stored_size:X} has {len(matches)} data.lst matches")
    return matches[0], len(matches)


def build(executable: bytes, data_list: bytes, header_data: bytes, archive: Path) -> dict[str, object]:
    header, entries = parse_header(header_data)
    records = parse_data_list(data_list)
    targets = [
        {"role": "primary_dialogue_font", "resource_id": 0x341, "load_call": "0x1420C",
         "resource_immediate": "0x14200", "object_global": "0x269174"},
        {"role": "secondary_psp_font", "resource_id": 43, "load_call": "0x5184",
         "resource_immediate": "0x5188", "arena_object_offset": "0x299680",
         "object_global": "0x269178"},
    ]
    results = []
    for target in targets:
        entry = entries[target["resource_id"]]
        payload = read_entry(archive, len(header_data), entry)
        record, match_count = identify_name(records, entry.stored_size)
        item = dict(target)
        item.update({"data_list_record": record, "data_list_size_match_count": match_count,
                     "monde_entry": {"index": entry.index, "offset": entry.offset,
                                     "offset_hex": f"0x{entry.offset:X}", "stored_size": entry.stored_size,
                                     "stored_size_hex": f"0x{entry.stored_size:X}", "flag": entry.flag},
                     "wrapper": wrapper_info(payload)})
        results.append(item)
    return {
        "executable_sha256": sha256(executable), "data_list_sha256": sha256(data_list),
        "monde_header": header, "monde_archive_size": archive.stat().st_size,
        "monde_archive_sha256": sha256(archive.read_bytes()), "resources": results,
        "static_flow": {
            "primary": "0x141DC sets a1=0x341 and reaches loader 0x4428C; archive I/O is performed through 0xF32C/0xF2A4",
            "secondary": "0x5184 calls 0xF32C with a1=43; the loaded arena base plus 0x299680 is stored as the secondary font object",
            "lookup": "0x149F4 selects globals 0x269174/0x269178 and 0x44370 reads their variable-record offset tables",
        },
        "conclusion": {
            "primary_origin": "monde.ys2 entry 833 / data.lst font_dia",
            "secondary_origin": "monde.ys2 entry 43 / data.lst font_psp",
            "both_wrapped": all(item["wrapper"]["marker"] == 8 for item in results),
            "closest_unresolved_boundary": "0xF2A4 archive decode/copy path; a standalone decoder/rebuilder is not implemented",
            "direct_replacement_ready": False,
            "reason": "resource origins and unpacked sizes are proven, but decoded SKI bytes and a round-trip archive replacement are not yet available",
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("data_list", type=Path)
    parser.add_argument("header", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--json-output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    if args.json_output.exists() and not args.overwrite:
        parser.error(f"output exists: {args.json_output} (use --overwrite)")
    result = build(args.executable.read_bytes(), args.data_list.read_bytes(),
                   args.header.read_bytes(), args.archive)
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
