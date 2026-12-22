#!/usr/bin/env python3
"""Analyze the existing Ys I & II Korean ISO's mapping, fonts, dialogue, and patch package."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

from PIL import Image

try:
    from tools.scripts.ys12_ski_font import parse_ski
    from tools.scripts.ys12_ski_glyph_preview import decode_glyph, index_from_code, load_font, render_atlas
    from tools.scripts.ys12_ys2_libre import decrypt_libre, parse_asn_sections
    from tools.scripts.ys12_ys2_monde import parse_header
except ModuleNotFoundError:
    from ys12_ski_font import parse_ski
    from ys12_ski_glyph_preview import decode_glyph, index_from_code, load_font, render_atlas
    from ys12_ys2_libre import decrypt_libre, parse_asn_sections
    from ys12_ys2_monde import parse_header


PATCH_MAGIC = b"YSKDIF01"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def jis_to_sjis(jis: int) -> int:
    row, cell = jis >> 8, jis & 0xFF
    if not (0x21 <= row <= 0x7E and 0x21 <= cell <= 0x7E):
        raise ValueError(f"invalid JIS row/cell: 0x{jis:04X}")
    lead = ((row - 0x21) // 2) + 0x81
    if lead > 0x9F:
        lead += 0x40
    if row & 1:
        trail = cell + 0x1F
        if trail >= 0x7F:
            trail += 1
    else:
        trail = cell + 0x7E
    return lead << 8 | trail


def mapping_report(original_ucs: bytes, korean_ucs: bytes,
                   original_jis: bytes, korean_jis: bytes) -> tuple[dict[str, object], dict[int, str]]:
    if not all(len(data) == 0x20000 for data in (original_ucs, korean_ucs, original_jis, korean_jis)):
        raise ValueError("conversion tables must each be 0x20000 bytes")
    changed_ucs = []
    code_to_character: dict[int, str] = {}
    for codepoint in range(0x10000):
        before = struct.unpack_from("<H", original_ucs, codepoint * 2)[0]
        after = struct.unpack_from("<H", korean_ucs, codepoint * 2)[0]
        if before != after:
            sjis = jis_to_sjis(after)
            changed_ucs.append({"unicode": codepoint, "character": chr(codepoint),
                                "jis": after, "sjis": sjis, "slot": index_from_code(sjis)})
            code_to_character[sjis] = chr(codepoint)
    changed_jis = []
    for jis in range(0x10000):
        before = struct.unpack_from("<H", original_jis, jis * 2)[0]
        after = struct.unpack_from("<H", korean_jis, jis * 2)[0]
        if before != after:
            changed_jis.append((jis, before, after))
    if len(changed_ucs) != len(changed_jis):
        raise ValueError("forward/reverse conversion change counts differ")
    for row in changed_ucs:
        if struct.unpack_from("<H", korean_jis, row["jis"] * 2)[0] != row["unicode"]:
            raise ValueError("conversion tables are not inverse for a Korean mapping")
    return ({"mapping_count": len(changed_ucs),
             "all_hangul_syllables": all(0xAC00 <= row["unicode"] <= 0xD7A3 for row in changed_ucs),
             "unicode_first": f"U+{changed_ucs[0]['unicode']:04X}",
             "unicode_last": f"U+{changed_ucs[-1]['unicode']:04X}",
             "jis_first": f"0x{changed_ucs[0]['jis']:04X}",
             "jis_last": f"0x{changed_ucs[-1]['jis']:04X}",
             "sjis_first": f"0x{changed_ucs[0]['sjis']:04X}",
             "sjis_last": f"0x{changed_ucs[-1]['sjis']:04X}",
             "slot_first": changed_ucs[0]["slot"], "slot_last": changed_ucs[-1]["slot"],
             "mappings": changed_ucs}, code_to_character)


def font_report(original: bytes, korean: bytes, mappings: list[dict[str, object]]) -> dict[str, object]:
    first, second = parse_ski(original), parse_ski(korean)
    changed = []
    sides, advances = set(), set()
    for row in mappings:
        index = int(row["slot"])
        before, after = decode_glyph(original, first, index), decode_glyph(korean, second, index)
        if before["pixels"] != after["pixels"] or before["advance"] != after["advance"]:
            changed.append(index)
        sides.add(after["side"]); advances.add(after["advance"])
    return {"original_sha256": sha256(original), "korean_sha256": sha256(korean),
            "same_unpacked_size": len(original) == len(korean), "unpacked_size": len(korean),
            "mapping_slots_changed": len(changed), "bitmap_sides": sorted(sides),
            "advance_widths": sorted(advances), "first_changed_slot": min(changed),
            "last_changed_slot": max(changed)}


def dialogue_decode(raw: bytes, code_map: dict[int, str]) -> str:
    result, cursor = [], 0
    while cursor < len(raw) and raw[cursor]:
        value = raw[cursor]
        if (0x81 <= value <= 0x9F or 0xE0 <= value <= 0xFC) and cursor + 1 < len(raw):
            code = value << 8 | raw[cursor + 1]
            if code in code_map:
                result.append(code_map[code])
            else:
                try:
                    result.append(raw[cursor:cursor + 2].decode("cp932"))
                except UnicodeDecodeError:
                    result.append(f"<{code:04X}>")
            cursor += 2
        elif value in (9, 10, 13):
            result.append({9: "\\t", 10: "\\n", 13: "\\r"}[value]); cursor += 1
        elif 0x20 <= value <= 0x7E:
            result.append(chr(value)); cursor += 1
        else:
            result.append(f"<{value:02X}>"); cursor += 1
    return "".join(result)


def ys1_samples(scena: bytes, code_map: dict[int, str], limit: int = 12) -> dict[str, object]:
    count, text_size = struct.unpack_from("<II", scena)
    lengths = struct.unpack_from(f"<{count}i", scena, 8)
    base = 8 + count * 4
    decoded = bytes(value ^ 0xA5 for value in scena[base:base + text_size])
    cursor, samples, korean_records = 0, [], 0
    for index, length in enumerate(lengths):
        if length < 0:
            continue
        raw = decoded[cursor:cursor + length].split(b"\0", 1)[0]; cursor += length
        text = dialogue_decode(raw, code_map)
        if any(character in code_map.values() for character in text):
            korean_records += 1
            if len(samples) < limit:
                samples.append({"index": index, "text": text})
    return {"record_count": count, "korean_record_count": korean_records, "samples": samples}


def ys2_samples(libre: bytes, code_map: dict[int, str], limit: int = 12) -> dict[str, object]:
    _, asn = decrypt_libre(libre)
    section = next(item for item in parse_asn_sections(asn) if item["type"] == 21)
    offsets, start, size = section["record_offsets"], int(section["data_start"]), int(section["data_size"])
    samples, korean_records = [], 0
    for index, relative in enumerate(offsets):
        end = offsets[index + 1] if index + 1 < len(offsets) else size
        record = asn[start + relative:start + end]
        flags = struct.unpack_from("<H", record, 2)[0]
        text_start = 4 + (2 if flags & 0x4000 else 0) + (2 if flags & 0x8000 else 0)
        text_start += 2 if flags & 0x2000 else 0
        text_start += 4 if flags & 0x1000 else 0
        text = dialogue_decode(record[text_start:].split(b"\0", 1)[0], code_map)
        if any(character in code_map.values() for character in text):
            korean_records += 1
            if len(samples) < limit:
                samples.append({"index": index, "text": text})
    return {"record_count": len(offsets), "korean_record_count": korean_records, "samples": samples}


def monde_report(header_data: bytes, original: bytes, korean: bytes) -> dict[str, object]:
    _, entries = parse_header(header_data)
    if len(original) != len(korean):
        raise ValueError("monde sizes differ")
    changed = []
    base = len(header_data)
    for entry in entries:
        start, end = base + entry.offset, base + entry.offset + entry.stored_size
        if original[start:end] != korean[start:end]:
            changed.append({"index": entry.index, "stored_size": entry.stored_size, "flag": entry.flag,
                            "original_sha256": sha256(original[start:end]),
                            "korean_sha256": sha256(korean[start:end])})
    return {"entry_count": len(entries), "changed_entry_count": len(changed), "changed_entries": changed}


def patch_package_report(data: bytes) -> dict[str, object]:
    offset = data.find(PATCH_MAGIC)
    if offset < 0 or offset + 104 > len(data):
        raise ValueError("YSKDIF01 header not found")
    version, chunk_size = struct.unpack_from("<II", data, offset + 8)
    source_size, target_size = struct.unpack_from("<QQ", data, offset + 16)
    operation_count = struct.unpack_from("<Q", data, offset + 96)[0]
    return {"container": "PE32 .NET Windows Forms with YSKDIF01 overlay",
            "overlay_offset": offset, "overlay_size": len(data) - offset,
            "version": version, "chunk_size": chunk_size,
            "source_size": source_size, "target_size": target_size,
            "source_sha256": data[offset + 32:offset + 64].hex().upper(),
            "target_sha256": data[offset + 64:offset + 96].hex().upper(),
            "operation_count": operation_count}


def render_korean_atlas(output: Path, dia: bytes, psp: bytes,
                        mappings: list[dict[str, object]], label_font: Path | None) -> None:
    by_char = {row["character"]: row for row in mappings}
    selected = [by_char[character] for character in "가나다라한"]
    font = load_font(label_font, 16)
    images = []
    for title, data in (("font_dia Korean glyphs", dia), ("font_psp Korean glyphs", psp)):
        parsed = parse_ski(data)
        entries = [(row["character"], decode_glyph(data, parsed, int(row["slot"]))) for row in selected]
        images.append(render_atlas(title, entries, font))
    canvas = Image.new("RGB", (images[0].width, sum(image.height for image in images)), "white")
    y = 0
    for image in images:
        canvas.paste(image, (0, y)); y += image.height
    canvas.save(output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help=".work analysis root containing original/ and korean/")
    parser.add_argument("patch_exe", type=Path)
    parser.add_argument("original_dia_ski", type=Path)
    parser.add_argument("original_psp_ski", type=Path)
    parser.add_argument("korean_dia_ski", type=Path)
    parser.add_argument("korean_psp_ski", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--atlas", type=Path, required=True)
    parser.add_argument("--label-font", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    for path in (args.output, args.atlas):
        if path.exists() and not args.overwrite:
            parser.error(f"output exists: {path} (use --overwrite)")
        path.parent.mkdir(parents=True, exist_ok=True)
    original = args.root / "original/PSP_GAME/USRDIR"
    korean = args.root / "korean/PSP_GAME/USRDIR"
    mapping, code_map = mapping_report(
        (original / "data/system/ucs2jis.bin").read_bytes(),
        (korean / "data/system/ucs2jis.bin").read_bytes(),
        (original / "data/system/jis2ucs.bin").read_bytes(),
        (korean / "data/system/jis2ucs.bin").read_bytes())
    dia_data, psp_data = args.korean_dia_ski.read_bytes(), args.korean_psp_ski.read_bytes()
    report = {"mapping": {key: value for key, value in mapping.items() if key != "mappings"},
              "fonts": {"font_dia": font_report(args.original_dia_ski.read_bytes(), dia_data, mapping["mappings"]),
                        "font_psp": font_report(args.original_psp_ski.read_bytes(), psp_data, mapping["mappings"])},
              "dialogue": {"ys1": ys1_samples((korean / "data/etc/scena.dat").read_bytes(), code_map),
                           "ys2": ys2_samples((korean / "data2/libre.ys2").read_bytes(), code_map)},
              "monde": monde_report((original / "data2/mondehed.ys2").read_bytes(),
                                    (original / "data2/monde.ys2").read_bytes(),
                                    (korean / "data2/monde.ys2").read_bytes()),
              "patch_package": patch_package_report(args.patch_exe.read_bytes())}
    report["patch_package"]["source_matches_original_iso"] = (
        report["patch_package"]["source_sha256"] == "ED9291D885F4633F5E0730B8D011C4DEABD0E960CFED880749B7F32CF7D8AFAD")
    report["patch_package"]["target_matches_korean_iso"] = (
        report["patch_package"]["target_sha256"] == "8C83072328CBFDB2C72172D7E47642D6C14C4B4B39783213695243F576C02942")
    render_korean_atlas(args.atlas, dia_data, psp_data, mapping["mappings"], args.label_font)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "atlas": str(args.atlas),
                      "mapping_count": report["mapping"]["mapping_count"],
                      "ys1_korean_records": report["dialogue"]["ys1"]["korean_record_count"],
                      "ys2_korean_records": report["dialogue"]["ys2"]["korean_record_count"],
                      "monde_changed_entries": report["monde"]["changed_entry_count"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
