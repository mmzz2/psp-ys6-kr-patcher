#!/usr/bin/env python3
"""Report Ys II single-byte font loading and CP932 font-object lookup indices."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def cp932_lookup_index(code: int) -> int:
    lead, trail = code >> 8, code & 0xFF
    if not (0x81 <= lead <= 0x9F or 0xE0 <= lead <= 0xFC): raise ValueError("not a renderer CP932 lead")
    if not (0x40 <= trail <= 0xFC) or trail == 0x7F: raise ValueError("not a renderer CP932 trail")
    normalized_lead = (lead + (0x7F if lead < 0xC0 else 0x3F)) & 0xFF
    normalized_trail = (trail - (0x40 if trail <= 0x7E else 0x41)) & 0xFF
    return normalized_lead * 188 + normalized_trail


def build(executable: bytes, font: bytes) -> dict[str, object]:
    samples = []
    for character in ("あ", "ア", "日", "テ", "オ"):
        encoded = character.encode("cp932")
        code = int.from_bytes(encoded, "big")
        samples.append({"character": character, "cp932_hex": f"0x{code:04X}", "lookup_index": cp932_lookup_index(code)})
    return {"executable_sha256": hashlib.sha256(executable).hexdigest().upper(),
            "font_sha256": hashlib.sha256(font).hexdigest().upper(),
            "single_byte_font": {"initializer": "0x15000", "stream_loader": "0x26C60", "stream_id": "0x23",
                                 "runtime_table": "0x26917C", "record_count": 320, "record_size": 84,
                                 "decoder": "variable-width/RLE-like stream; each runtime record is cleared then width and bitmap rows are expanded",
                                 "font_ys_relation": "strong source candidate via stream 0x23, but filename-to-ID table is not statically named"},
            "double_byte_font": {"renderer": "0x149F4", "lookup": "0x44370",
                                 "primary_object_global": "0x269174", "secondary_object_global": "0x269178",
                                 "primary_initializer": "0x141DC -> 0x4428C, file/resource ID 0x341",
                                 "secondary_initializer": "0x3F08, copied memory image +0x299680",
                                 "object_format": "u16 table base/count followed by u32 variable-record offsets; 0x44370 returns object + header*4 + offset[index] + 2",
                                 "font_ys_relation": "not connected; double-byte glyphs use separate font objects"},
            "lookup_formula": "normalized_lead * 188 + normalized_trail; lead += 0x7F (<0xC0) else 0x3F; trail -= 0x40 (<=0x7E) else 0x41",
            "samples": samples,
            "conclusion": {"font_ys_fixed_72_byte_hypothesis": "rejected",
                           "confirmed_patchable_double_byte_slots": 0,
                           "reason": "CP932 lookup indices are proven, but their glyph records are in separate runtime font objects whose patchable ISO source is not identified.",
                           "next_viable_options": ["identify/rebuild resource 0x341 and secondary font memory image",
                                                   "patch 0x149F4/0x44370 to redirect selected CP932 indices to a custom Hangul glyph table"]}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("executable", type=Path); parser.add_argument("font", type=Path)
    parser.add_argument("--json-output", type=Path, required=True); parser.add_argument("--overwrite", action="store_true"); args = parser.parse_args(argv)
    if args.json_output.exists() and not args.overwrite: parser.error(f"output exists: {args.json_output} (use --overwrite)")
    result = build(args.executable.read_bytes(), args.font.read_bytes()); args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"); print(json.dumps(result, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__": raise SystemExit(main())
