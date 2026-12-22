#!/usr/bin/env python3
"""Audit Ys II text codes and font.ys capacity for Hangul feasibility."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import struct
from collections import Counter
from io import StringIO
from pathlib import Path

try:
    from tools.scripts.ys12_ys2_libre import decrypt_libre, load_character_map, parse_asn_sections
except ModuleNotFoundError:
    from ys12_ys2_libre import decrypt_libre, load_character_map, parse_asn_sections

LEADS = tuple(range(0x81, 0xA0)) + tuple(range(0xE0, 0xFD))
TRAILS = tuple(range(0x40, 0x7F)) + tuple(range(0x80, 0xFD))
SINGLE_ALIAS_POOL = (0x80, *range(0xA0, 0xE0), 0xFD, 0xFE, 0xFF)


def text_payloads(asn: bytes) -> list[bytes]:
    section = next(item for item in parse_asn_sections(asn) if item["type"] == 21)
    result = []; offsets = section["record_offsets"]
    for index, relative in enumerate(offsets):
        end = offsets[index + 1] if index + 1 < len(offsets) else section["data_size"]
        raw = asn[section["data_start"] + relative:section["data_start"] + end]
        flags = struct.unpack_from("<H", raw, 2)[0]; start = 4
        start += 2 if flags & 0x4000 else 0; start += 2 if flags & 0x8000 else 0
        start += 2 if flags & 0x2000 else 0; start += 4 if flags & 0x1000 else 0
        result.append(raw[start:].split(b"\0", 1)[0])
    return result


def code_usage(payloads: list[bytes]) -> tuple[Counter[int], Counter[int]]:
    singles: Counter[int] = Counter(); pairs: Counter[int] = Counter()
    for raw in payloads:
        cursor = 0
        while cursor < len(raw):
            first = raw[cursor]
            if first in LEADS and cursor + 1 < len(raw):
                pairs[(first << 8) | raw[cursor + 1]] += 1; cursor += 2
            else:
                singles[first] += 1; cursor += 1
    return singles, pairs


def valid_cp932_pairs() -> dict[int, str]:
    result = {}
    for lead in LEADS:
        for trail in TRAILS:
            code = (lead << 8) | trail
            try: text = bytes((lead, trail)).decode("cp932")
            except UnicodeDecodeError: continue
            if len(text) == 1: result[code] = text
    return result


def build(executable: bytes, libre: bytes, font: bytes) -> dict[str, object]:
    _, asn = decrypt_libre(libre); cmap = load_character_map(executable)
    singles, pairs = code_usage(text_payloads(asn)); valid_pairs = valid_cp932_pairs()
    single_candidates = [code for code in SINGLE_ALIAS_POOL if not singles[code]]
    unused_pairs = [code for code in valid_pairs if not pairs[code]]
    record_size = 24 * 24 // 8; padded_count = (len(font) + record_size - 1) // record_size
    padding = padded_count * record_size - len(font)
    return {"executable_sha256": hashlib.sha256(executable).hexdigest().upper(),
            "libre_sha256": hashlib.sha256(libre).hexdigest().upper(), "font_sha256": hashlib.sha256(font).hexdigest().upper(),
            "renderer": {"single_byte_table_address": "0x26917C", "single_byte_record_size": 84,
                         "single_byte_index": "byte - 0x20, with optional kana remap",
                         "double_byte_handler": "0x149F4", "double_byte_leads": "0x81-0x9F, 0xE0-0xFC",
                         "double_byte_font_objects": ["0x269174", "0x269178"]},
            "font_candidate": {"path": "data/etc/font.ys", "size": len(font),
                               "candidate_geometry": "24x24 1bpp, 72 bytes per glyph",
                               "candidate_glyph_count_after_zero_padding": padded_count,
                               "required_trailing_zero_padding": padding,
                               "mapping_status": "candidate_only; runtime loader/code-to-file-record mapping not yet proven"},
            "usage": {"type21_record_count": len(text_payloads(asn)), "single_byte_unique": len(singles),
                      "double_byte_unique": len(pairs), "double_byte_uses": sum(pairs.values()),
                      "valid_cp932_pair_count": len(valid_pairs), "unused_valid_cp932_pair_count_in_type21": len(unused_pairs)},
            "single_byte_alias_candidates": [{"code": code, "code_hex": f"0x{code:02X}", "map_character": cmap[code]}
                                             for code in single_candidates],
            "unused_cp932_candidates": [{"code": code, "code_hex": f"0x{code:04X}", "character": valid_pairs[code]}
                                        for code in unused_pairs],
            "conclusion": {"single_byte_hangul_capacity": len(single_candidates),
                           "single_byte_sufficient": False,
                           "limited_hangul_requires": "replacing unused double-byte glyphs after font mapping is proven, or patching the renderer",
                           "full_cp949_direct_input": "unsupported because CP949 lead bytes such as 0xB0 are parsed as single-byte characters"}}


def candidates_tsv(result: dict[str, object]) -> str:
    output = StringIO(newline=""); fields = ["kind", "code_hex", "character"]
    writer = csv.DictWriter(output, fieldnames=fields, delimiter="\t", lineterminator="\n"); writer.writeheader()
    for row in result["single_byte_alias_candidates"]:
        writer.writerow({"kind": "single_byte", "code_hex": row["code_hex"], "character": row["map_character"]})
    for row in result["unused_cp932_candidates"]:
        writer.writerow({"kind": "unused_cp932_in_type21", "code_hex": row["code_hex"], "character": row["character"]})
    return output.getvalue()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("executable", type=Path); parser.add_argument("libre", type=Path); parser.add_argument("font", type=Path)
    parser.add_argument("--json-output", type=Path, required=True); parser.add_argument("--tsv-output", type=Path, required=True); parser.add_argument("--overwrite", action="store_true"); args = parser.parse_args(argv)
    for path in (args.json_output, args.tsv_output):
        if path.exists() and not args.overwrite: parser.error(f"output exists: {path} (use --overwrite)")
    result = build(args.executable.read_bytes(), args.libre.read_bytes(), args.font.read_bytes())
    args.json_output.parent.mkdir(parents=True, exist_ok=True); args.json_output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    args.tsv_output.parent.mkdir(parents=True, exist_ok=True); args.tsv_output.write_text(candidates_tsv(result), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("unused_cp932_candidates",)}, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__": raise SystemExit(main())
