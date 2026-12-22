#!/usr/bin/env python3
"""Inspect Ys Chronicles SKI font offset tables and CP932 slots."""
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
    from tools.scripts.ys12_ys2_font_feasibility import code_usage, text_payloads
    from tools.scripts.ys12_ys2_libre import decrypt_libre
except ModuleNotFoundError:
    from ys12_ys2_font_feasibility import code_usage, text_payloads
    from ys12_ys2_libre import decrypt_libre


class SkiError(ValueError):
    pass


def code_from_index(index: int) -> int:
    if not 0 <= index < 47 * 188:
        raise ValueError("SKI index outside the 0x81-0x9F/0xE0-0xEF table")
    lead_row, trail_index = divmod(index, 188)
    lead = 0x81 + lead_row if lead_row < 31 else 0xE0 + lead_row - 31
    trail = 0x40 + trail_index if trail_index < 63 else 0x41 + trail_index
    return (lead << 8) | trail


def parse_record(data: bytes, start: int, limit: int) -> dict[str, int]:
    if start + 16 > limit:
        raise SkiError(f"record header at 0x{start:X} exceeds its boundary")
    width, line_count = struct.unpack_from("<HH", data, start + 4)
    if not 1 <= width <= 64 or not 1 <= line_count <= 64:
        raise SkiError(f"implausible dimensions {width}x{line_count} at 0x{start:X}")
    row_data = start + 16 + line_count * 4
    if row_data > limit:
        raise SkiError(f"row table at 0x{start:X} exceeds its boundary")
    rows = [struct.unpack_from("<HH", data, start + 16 + index * 4)
            for index in range(line_count)]
    row_offsets = [row[0] for row in rows]
    if row_offsets[0] != 0 or any(right < left for left, right in zip(row_offsets, row_offsets[1:])):
        raise SkiError(f"invalid row offsets at 0x{start:X}")
    if any(row_data + offset >= limit for offset in row_offsets):
        raise SkiError(f"row offset outside record at 0x{start:X}")
    if any(count == 0 for _, count in rows):
        raise SkiError(f"zero row packet count at 0x{start:X}")
    return {"width": width, "line_count": line_count, "row_data_offset": row_data - start,
            "last_row_offset": row_offsets[-1], "span": limit - start}


def parse_ski(data: bytes) -> dict[str, object]:
    if len(data) < 6:
        raise SkiError("SKI file is too short")
    count = struct.unpack_from("<H", data)[0]
    table_end = 2 + count * 4
    if count != 47 * 188 or table_end > len(data):
        raise SkiError(f"unexpected SKI count/table: {count}, 0x{table_end:X}")
    offsets = list(struct.unpack_from(f"<{count}I", data, 2))
    data_base = table_end
    if any(data_base + offset >= len(data) for offset in offsets):
        raise SkiError("glyph offset outside SKI data")
    unique = sorted(set(offsets))
    records = {}
    for position, offset in enumerate(unique):
        limit_offset = unique[position + 1] if position + 1 < len(unique) else len(data) - data_base
        if limit_offset <= offset:
            raise SkiError("non-increasing unique glyph offsets")
        records[offset] = parse_record(data, data_base + offset, data_base + limit_offset)
    usage = Counter(offsets)
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest().upper(),
            "slot_count": count, "table_end": table_end, "data_base": data_base,
            "unique_record_count": len(unique), "shared_slot_count": sum(value - 1 for value in usage.values()),
            "blank_offset": offsets[0], "blank_shared_slot_count": usage[offsets[0]],
            "offsets": offsets, "records": records}


def display_character(code: int) -> str | None:
    try:
        value = bytes((code >> 8, code & 0xFF)).decode("cp932")
    except UnicodeDecodeError:
        return None
    return value if len(value) == 1 else None


def build(font_dia: bytes, font_psp: bytes, libre: bytes) -> tuple[dict[str, object], list[dict[str, object]]]:
    dia = parse_ski(font_dia)
    psp = parse_ski(font_psp)
    _, asn = decrypt_libre(libre)
    _, used_pairs = code_usage(text_payloads(asn))
    rows = []
    for index in range(dia["slot_count"]):
        code = code_from_index(index)
        dia_offset, psp_offset = dia["offsets"][index], psp["offsets"][index]
        character = display_character(code)
        rows.append({"index": index, "code": code, "code_hex": f"0x{code:04X}",
                     "character": character, "cp932_decodable": character is not None,
                     "type21_uses": used_pairs[code], "dia_offset": dia_offset,
                     "psp_offset": psp_offset, "dia_blank": dia_offset == dia["blank_offset"],
                     "psp_blank": psp_offset == psp["blank_offset"],
                     "safe_blank_candidate": not used_pairs[code] and
                                             dia_offset == dia["blank_offset"] and
                                             psp_offset == psp["blank_offset"]})
    safe = [row for row in rows if row["safe_blank_candidate"]]
    known = []
    for character in ("あ", "ア", "日", "テ", "オ"):
        raw = character.encode("cp932")
        code = int.from_bytes(raw, "big")
        known.append(next(row for row in rows if row["code"] == code))
    report = {"font_dia": {key: value for key, value in dia.items() if key not in ("offsets", "records")},
              "font_psp": {key: value for key, value in psp.items() if key not in ("offsets", "records")},
              "records": {"font_dia_validated": len(dia["records"]),
                          "font_psp_validated": len(psp["records"])},
              "slots": {"total": len(rows), "cp932_decodable": sum(r["cp932_decodable"] for r in rows),
                        "used_in_type21": sum(r["type21_uses"] > 0 for r in rows),
                        "unused_in_type21": sum(r["type21_uses"] == 0 for r in rows),
                        "blank_in_both": sum(r["dia_blank"] and r["psp_blank"] for r in rows),
                        "safe_blank_candidates": len(safe),
                        "safe_blank_cp932_decodable": sum(r["cp932_decodable"] for r in safe),
                        "safe_blank_raw_code_only": sum(not r["cp932_decodable"] for r in safe)},
              "known_samples": known,
              "safe_candidate_first_20": safe[:20]}
    return report, rows


def rows_tsv(rows: list[dict[str, object]]) -> str:
    fields = ["index", "code_hex", "character", "cp932_decodable", "type21_uses",
              "dia_offset", "psp_offset", "dia_blank", "psp_blank", "safe_blank_candidate"]
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: row[key] for key in fields})
    return stream.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font_dia", type=Path)
    parser.add_argument("font_psp", type=Path)
    parser.add_argument("libre", type=Path)
    parser.add_argument("--json-output", type=Path, required=True)
    parser.add_argument("--tsv-output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    for output in (args.json_output, args.tsv_output):
        if output.exists() and not args.overwrite:
            parser.error(f"output exists: {output} (use --overwrite)")
    report, rows = build(args.font_dia.read_bytes(), args.font_psp.read_bytes(), args.libre.read_bytes())
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    args.tsv_output.parent.mkdir(parents=True, exist_ok=True)
    args.tsv_output.write_text(rows_tsv(rows), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
