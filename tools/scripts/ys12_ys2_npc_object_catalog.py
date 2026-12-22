#!/usr/bin/env python3
"""Catalog Ys II scenario opcode 0x84 object-to-type8 assignments."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import struct
from io import StringIO
from pathlib import Path

try:
    from tools.scripts.ys12_ys2_event_disasm import apply_psp_relocations, disassemble_record, elf_layout
    from tools.scripts.ys12_ys2_libre import decrypt_libre, extract_text_records, load_character_map, parse_asn_sections
except ModuleNotFoundError:
    from ys12_ys2_event_disasm import apply_psp_relocations, disassemble_record, elf_layout
    from ys12_ys2_libre import decrypt_libre, extract_text_records, load_character_map, parse_asn_sections

RUNTIME_CONFIRMED = {(2, 364, 10, 776), (2, 667, 73, 785), (2, 735, 75, 787)}


def actor_setup_blocks(raw: bytes) -> list[dict[str, object]]:
    """Recognize the strict 0x80/0x84/0xAA/0xA6 actor setup template."""
    blocks = []
    for offset in range(max(0, len(raw) - 33)):
        if (raw[offset] != 0x80 or raw[offset + 11] != 0x84 or
                raw[offset + 16] != 0xAA or raw[offset + 29] != 0xA6):
            continue
        transform = list(struct.unpack_from("<5H", raw, offset + 1))
        assignment = list(struct.unpack_from("<2H", raw, offset + 12))
        actor_110 = list(struct.unpack_from("<6H", raw, offset + 17))
        actor_c4 = list(struct.unpack_from("<2H", raw, offset + 30))
        ids = (transform[0], assignment[0], actor_110[0], actor_c4[0])
        if len(set(ids)) != 1:
            continue
        blocks.append({"block_offset": offset, "object_id": ids[0], "type8_index": assignment[1],
                       "transform_values": transform[1:], "actor_110_values": actor_110[1:],
                       "actor_c4_value": actor_c4[1]})
    return blocks


def actor_descriptors(executable: bytes, asn: bytes, count: int = 256) -> list[dict[str, object]]:
    image, _ = apply_psp_relocations(executable)
    segments, _ = elf_layout(executable)
    address = 0x1479E8
    segment = next(s for s in segments if s["vaddr"] <= address < s["vaddr"] + s["filesz"])
    base = segment["offset"] + address - segment["vaddr"]
    texts = extract_text_records(asn, load_character_map(executable))
    descriptors = []
    for object_id in range(count):
        scale_a, scale_b, profile_id, name_index, kind, extent, reserved = struct.unpack_from("<ffHHBBH", image, base + object_id * 16)
        descriptors.append({"object_id": object_id, "descriptor_address": f"0x{address + object_id * 16:X}",
                            "scale_a": scale_a, "scale_b": scale_b, "actor_profile_id": profile_id,
                            "name_type21_index": name_index,
                            "name": texts[name_index]["text"] if name_index < len(texts) else None,
                            "kind": kind, "extent": extent, "reserved": reserved})
    return descriptors


def build_catalog(executable: bytes, libre: bytes) -> dict[str, object]:
    # Handler addresses are metadata only for this byte-stream traversal. The
    # executable argument is retained for source identity and reproducibility.
    handlers = [0] * 220
    _, asn = decrypt_libre(libre)
    type5 = next(section for section in parse_asn_sections(asn) if section["type"] == 5)
    descriptors = actor_descriptors(executable, asn)
    descriptor_by_id = {int(item["object_id"]): item for item in descriptors}
    offsets = type5["record_offsets"]
    rows = []; setup_blocks = []
    for record_index, relative in enumerate(offsets):
        end = offsets[record_index + 1] if record_index + 1 < len(offsets) else type5["data_size"]
        raw = asn[type5["data_start"] + relative:type5["data_start"] + end]
        _, commands = disassemble_record(raw, [], handlers)
        record_blocks = actor_setup_blocks(raw)
        block_by_assignment = {int(block["block_offset"]) + 11: block for block in record_blocks}
        for block in record_blocks:
            setup_blocks.append({"type5_index": record_index, **block})
        decoded = {int(command["offset"]): command for command in commands if command.get("kind") == "assign_object_type8"}
        for offset in range(max(0, len(raw) - 4)):
            if raw[offset] != 0x84:
                continue
            object_id = int.from_bytes(raw[offset + 1:offset + 3], "little")
            event_index = int.from_bytes(raw[offset + 3:offset + 5], "little")
            if object_id >= 256 or event_index >= 1574:
                continue
            key = (record_index, offset, object_id, event_index)
            evidence = "runtime_confirmed" if key in RUNTIME_CONFIRMED else ("decoded_opcode" if offset in decoded else "raw_opcode_candidate")
            row = {"type5_index": record_index, "command_offset": offset,
                   "object_id": object_id, "type8_index": event_index, "evidence": evidence,
                   "actor_setup": "strict_template" if offset in block_by_assignment else ""}
            descriptor = descriptor_by_id.get(object_id)
            if descriptor:
                row.update(actor_profile_id=descriptor["actor_profile_id"], name_type21_index=descriptor["name_type21_index"],
                           name=descriptor["name"], actor_kind=descriptor["kind"], actor_extent=descriptor["extent"])
            if offset in block_by_assignment:
                block = block_by_assignment[offset]
                row.update(transform_values=block["transform_values"], actor_110_values=block["actor_110_values"],
                           actor_c4_value=block["actor_c4_value"])
            rows.append(row)
    counts = {kind: sum(row["evidence"] == kind for row in rows)
              for kind in ("runtime_confirmed", "decoded_opcode", "raw_opcode_candidate")}
    return {"executable_sha256": hashlib.sha256(executable).hexdigest().upper(),
            "libre_sha256": hashlib.sha256(libre).hexdigest().upper(),
            "source": {"section_type": 5, "opcode": "0x84", "handler": "0xAAF0C",
                       "operand_layout": "u16 object_id, u16 type8_index",
                       "runtime_store": "actor +0x21E (interaction subrecord +0x02)"},
            "record_count": len(offsets), "mapping_count": len(rows), "evidence_counts": counts,
            "actor_descriptor_table": {"address": "0x1479E8", "stride": 16, "count": len(descriptors),
                                       "lookup": "0x10B60", "consumer": "0x8CCEC",
                                       "name_parser": "0xA5DB4 (type 21)",
                                       "field_note": "+0x08 is copied to actor +0x1DC and is labeled actor_profile_id; no direct monde index is proven."},
            "actor_setup_template": {"opcodes": ["0x80", "0x84", "0xAA", "0xA6"],
                                     "strict_block_size": 34, "match_count": len(setup_blocks),
                                     "field_note": "0xA6 actor +0xC4 value is a resource/state candidate, not a proven name or graphics ID."},
            "caution": "raw_opcode_candidate rows are byte-pattern candidates, not proven instruction boundaries.",
            "actor_descriptors": descriptors, "actor_setup_blocks": setup_blocks, "mappings": rows}


def to_tsv(rows: list[dict[str, object]]) -> str:
    output = StringIO(newline="")
    fields = ["type5_index", "command_offset", "object_id", "type8_index", "evidence",
              "name", "name_type21_index", "actor_profile_id", "actor_kind", "actor_extent",
              "actor_setup", "transform_values", "actor_110_values", "actor_c4_value"]
    writer = csv.DictWriter(output, fieldnames=fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        rendered = dict(row)
        for key in ("transform_values", "actor_110_values"):
            if key in rendered: rendered[key] = ",".join(map(str, rendered[key]))
        writer.writerow(rendered)
    return output.getvalue()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path); parser.add_argument("libre", type=Path)
    parser.add_argument("--json-output", type=Path, required=True); parser.add_argument("--tsv-output", type=Path)
    parser.add_argument("--overwrite", action="store_true"); args = parser.parse_args(argv)
    for path in (args.json_output, args.tsv_output):
        if path and path.exists() and not args.overwrite: parser.error(f"output exists: {path} (use --overwrite)")
    result = build_catalog(args.executable.read_bytes(), args.libre.read_bytes())
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.tsv_output:
        args.tsv_output.parent.mkdir(parents=True, exist_ok=True); args.tsv_output.write_text(to_tsv(result["mappings"]), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("mappings", "actor_setup_blocks", "actor_descriptors")}, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__": raise SystemExit(main())
