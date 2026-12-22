#!/usr/bin/env python3
"""Recover the Ys II table formerly misidentified as an owner table."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

try:
    from tools.scripts.ys12_ys2_event_disasm import apply_psp_relocations, elf_layout
except ModuleNotFoundError:
    from ys12_ys2_event_disasm import apply_psp_relocations, elf_layout

OWNER_TABLE_VADDR = 0x148548
OWNER_TABLE_END_VADDR = 0x148A28
OWNER_RECORD_SIZE = 16
OWNER_XOR_BYTE0 = 0xA5
OWNER_XOR_U16 = 0xFDFD


def decrypt_owner_record(raw: bytes) -> bytes:
    if len(raw) != OWNER_RECORD_SIZE:
        raise ValueError("owner record must be 16 bytes")
    result = bytearray(raw)
    result[0] ^= OWNER_XOR_BYTE0
    for offset in (2, 4, 6):
        struct.pack_into("<H", result, offset, struct.unpack_from("<H", result, offset)[0] ^ OWNER_XOR_U16)
    return bytes(result)


def recover_owner_records(executable: bytes) -> list[dict[str, object]]:
    image, _ = apply_psp_relocations(executable)
    segments, _ = elf_layout(executable)
    segment = next(s for s in segments if s["vaddr"] <= OWNER_TABLE_VADDR < s["vaddr"] + s["filesz"])
    start = segment["offset"] + OWNER_TABLE_VADDR - segment["vaddr"]
    count = (OWNER_TABLE_END_VADDR - OWNER_TABLE_VADDR) // OWNER_RECORD_SIZE
    def read_string(address: int) -> str | None:
        target = next((s for s in segments if s["vaddr"] <= address < s["vaddr"] + s["filesz"]), None)
        if target is None:
            return None
        offset = target["offset"] + address - target["vaddr"]
        end = image.find(0, offset, min(len(image), offset + 256))
        if end < 0:
            return None
        return bytes(image[offset:end]).decode("cp932", "replace")
    records = []
    for owner_id in range(count):
        encrypted = bytes(image[start + owner_id * OWNER_RECORD_SIZE:start + (owner_id + 1) * OWNER_RECORD_SIZE])
        plain = decrypt_owner_record(encrypted)
        flags, group, value2, value4, event_index, pointer8, pointer12 = struct.unpack("<BBHHHII", plain)
        records.append({"owner_id": owner_id, "flags": flags, "group": group, "value2": value2,
                        "value4": value4, "event_index": event_index,
                        "pointer8": pointer8, "pointer8_hex": f"0x{pointer8:X}",
                        "display_name": read_string(pointer8),
                        "pointer12": pointer12, "pointer12_hex": f"0x{pointer12:X}",
                        "english_name": read_string(pointer12),
                        "encrypted_hex": encrypted.hex().upper(), "decrypted_hex": plain.hex().upper()})
    return records


def build_analysis(executable: bytes) -> dict[str, object]:
    records = recover_owner_records(executable)
    reverse: dict[int, list[int]] = {}
    for record in records:
        reverse.setdefault(int(record["event_index"]), []).append(int(record["owner_id"]))
    return {
        "executable_sha256": hashlib.sha256(executable).hexdigest().upper(),
        "classification": "item_definition_and_item_use_event_table",
        "former_owner_hypothesis": "rejected_by_decrypted_item-name pointers",
        "table": {"start_vaddr": "0x148548", "end_vaddr": "0x148A28", "record_size": 16,
                  "record_count": len(records), "event_index_offset": 6},
        "writer": {"function": "0x10CE4", "startup_entry": "0x10C34", "startup_callsite": "0x1448",
                   "operation": "byte +0 ^= 0xA5; u16 +2/+4/+6 ^= 0xFDFD; advance 0x10 until 0x148A28"},
        "consumer": {"item_record_lookup": "0x10B4C", "item_event_init": "0xA5A78",
                     "direct_callsites": ["0xCF5C8", "0xCF7D8"]},
        "event_index_range": {"minimum": min(reverse), "maximum": max(reverse),
                              "unique_count": len(reverse), "reverse_owner_ids": reverse},
        "records": records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--json-output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    if args.json_output.exists() and not args.overwrite:
        parser.error(f"output exists: {args.json_output} (use --overwrite)")
    result = build_analysis(args.executable.read_bytes())
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "records"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
