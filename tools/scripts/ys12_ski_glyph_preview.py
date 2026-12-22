#!/usr/bin/env python3
"""Render Ys I & II Chronicles SKI font glyph records as deterministic PNG atlases.

The row RLE grammar was cross-checked against TwnKey/YCTT's MIT-licensed
YsFontConverter implementation and independently validated on the PSP fonts.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    from tools.scripts.ys12_ski_font import code_from_index, display_character, parse_ski
except ModuleNotFoundError:
    from ys12_ski_font import code_from_index, display_character, parse_ski


KNOWN = ("あ", "ア", "日", "テ", "オ")
SCALE = 9
CELL_WIDTH = 230
CELL_HEIGHT = 242


class GlyphError(ValueError):
    pass


def index_from_code(code: int) -> int:
    lead, trail = code >> 8, code & 0xFF
    if 0x81 <= lead <= 0x9F:
        lead_index = lead - 0x81
    elif 0xE0 <= lead <= 0xEF:
        lead_index = 31 + lead - 0xE0
    else:
        raise GlyphError(f"unsupported lead byte: 0x{lead:02X}")
    if 0x40 <= trail <= 0x7E:
        trail_index = trail - 0x40
    elif 0x80 <= trail <= 0xFC:
        trail_index = trail - 0x41
    else:
        raise GlyphError(f"unsupported trail byte: 0x{trail:02X}")
    return lead_index * 188 + trail_index


def decode_glyph(data: bytes, parsed: dict[str, object], index: int) -> dict[str, object]:
    if not 0 <= index < int(parsed["slot_count"]):
        raise GlyphError(f"slot index outside table: {index}")
    offset = parsed["offsets"][index]
    record = parsed["records"][offset]
    start = int(parsed["data_base"]) + offset
    advance, side = struct.unpack_from("<HH", data, start + 4)
    row_base = start + 16 + side * 4
    rows = [struct.unpack_from("<HH", data, start + 16 + row * 4) for row in range(side)]
    pixels: list[list[int]] = []
    for row_index, (row_offset, packet_count) in enumerate(rows):
        position = row_base + row_offset
        row_limit = (row_base + rows[row_index + 1][0]
                     if row_index + 1 < side else start + int(record["span"]))
        x = 0
        decoded: list[int] = []
        runs = 0
        while x < side:
            if position >= row_limit:
                raise GlyphError(f"truncated transparent run in row {row_index}")
            skip = data[position]
            position += 1
            if x + skip > side:
                raise GlyphError(f"transparent run exceeds row {row_index}")
            decoded.extend([0] * skip)
            x += skip
            if x == side:
                break
            if position >= row_limit:
                raise GlyphError(f"truncated opaque run in row {row_index}")
            count = data[position]
            position += 1
            if count == 0 or x + count > side:
                raise GlyphError(f"invalid opaque run in row {row_index}")
            byte_count = (count + 1) // 2
            if position + byte_count > row_limit:
                raise GlyphError(f"truncated alpha nibbles in row {row_index}")
            values: list[int] = []
            for value in data[position:position + byte_count]:
                values.extend((value & 0x0F, value >> 4))
            position += byte_count
            decoded.extend(values[:count])
            x += count
            runs += 1
        expected_end = (row_base + rows[row_index + 1][0]
                        if row_index + 1 < side else position)
        if position != expected_end:
            padding = data[position:expected_end]
            if position > expected_end or any(padding):
                raise GlyphError(f"row {row_index} does not consume its declared byte range")
        if packet_count < 1:
            raise GlyphError(f"invalid row metadata in row {row_index}")
        pixels.append(decoded)
    return {"index": index, "code": code_from_index(index), "offset": offset,
            "advance": advance, "side": side, "pixels": pixels,
            "nonzero_pixels": sum(value != 0 for row in pixels for value in row),
            "max_alpha": max(value for row in pixels for value in row)}


def glyph_image(glyph: dict[str, object]) -> Image.Image:
    side = int(glyph["side"])
    image = Image.new("L", (side, side), 255)
    image.putdata([255 - value * 17 for row in glyph["pixels"] for value in row])
    return image


def load_font(path: Path | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path and path.is_file():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)


def render_atlas(title: str, entries: list[tuple[str, dict[str, object]]], label_font: ImageFont.ImageFont) -> Image.Image:
    width = CELL_WIDTH * len(entries)
    canvas = Image.new("RGB", (width, CELL_HEIGHT), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((10, 7), title, fill="black", font=label_font)
    for column, (label, glyph) in enumerate(entries):
        left = column * CELL_WIDTH
        raw = glyph_image(glyph)
        enlarged = raw.resize((raw.width * SCALE, raw.height * SCALE), Image.Resampling.NEAREST)
        draw.rectangle((left, 0, left + CELL_WIDTH - 1, CELL_HEIGHT - 1), outline="#AAAAAA")
        draw.text((left + 8, 34), label, fill="black", font=label_font)
        draw.text((left + 8, 58), f"code {glyph['code']:04X}  index {glyph['index']}", fill="black", font=label_font)
        draw.text((left + 8, 78), f"offset {glyph['offset']:X}  advance {glyph['advance']}  {glyph['side']}x{glyph['side']}", fill="black", font=label_font)
        canvas.paste(enlarged, (left + 8, 102))
        canvas.paste(raw.convert("RGB"), (left + 170, 104))
    return canvas


def known_entries(data: bytes, parsed: dict[str, object]) -> list[tuple[str, dict[str, object]]]:
    result = []
    for character in KNOWN:
        code = int.from_bytes(character.encode("cp932"), "big")
        result.append((character, decode_glyph(data, parsed, index_from_code(code))))
    return result


def safe_sample_indices(tsv_path: Path) -> list[int]:
    decoded, raw = [], []
    with tsv_path.open("r", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if row["safe_blank_candidate"] != "True":
                continue
            target = decoded if row["cp932_decodable"] == "True" else raw
            if len(target) < 4:
                target.append(int(row["index"]))
    if len(decoded) != 4 or len(raw) != 4:
        raise GlyphError("could not select four decoded and four raw safe blank samples")
    return decoded + raw


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font_dia", type=Path)
    parser.add_argument("font_psp", type=Path)
    parser.add_argument("slots_tsv", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--label-font", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    outputs = [args.output_dir / name for name in (
        "font_dia-known-glyphs.png", "font_psp-known-glyphs.png",
        "font-comparison.png", "blank-slot-samples.png", "glyph-preview-report.json")]
    if not args.overwrite and any(path.exists() for path in outputs):
        parser.error("an output exists (use --overwrite)")
    dia_data, psp_data = args.font_dia.read_bytes(), args.font_psp.read_bytes()
    dia, psp = parse_ski(dia_data), parse_ski(psp_data)
    dia_known, psp_known = known_entries(dia_data, dia), known_entries(psp_data, psp)
    label_font = load_font(args.label_font, 16)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    render_atlas("font_dia known glyphs", dia_known, label_font).save(outputs[0])
    render_atlas("font_psp known glyphs", psp_known, label_font).save(outputs[1])
    comparisons = [(f"dia {label}", glyph) for label, glyph in dia_known]
    comparisons += [(f"psp {label}", glyph) for label, glyph in psp_known]
    top = render_atlas("font comparison: font_dia", comparisons[:5], label_font)
    bottom = render_atlas("font comparison: font_psp", comparisons[5:], label_font)
    comparison = Image.new("RGB", (top.width, top.height * 2), "white")
    comparison.paste(top, (0, 0)); comparison.paste(bottom, (0, top.height)); comparison.save(outputs[2])
    blank_entries = []
    for index in safe_sample_indices(args.slots_tsv):
        dia_glyph, psp_glyph = decode_glyph(dia_data, dia, index), decode_glyph(psp_data, psp, index)
        character = display_character(code_from_index(index)) or "raw"
        blank_entries.append((character, dia_glyph))
        if dia_glyph["nonzero_pixels"] or psp_glyph["nonzero_pixels"]:
            raise GlyphError(f"safe blank sample {index} contains pixels")
    blank_top = render_atlas("safe blank samples 1-4", blank_entries[:4], label_font)
    blank_bottom = render_atlas("safe blank samples 5-8", blank_entries[4:], label_font)
    blanks = Image.new("RGB", (blank_top.width, blank_top.height * 2), "white")
    blanks.paste(blank_top, (0, 0)); blanks.paste(blank_bottom, (0, blank_top.height)); blanks.save(outputs[3])
    report = {"format": {"bitmap_side_field": "line_count", "advance_field": "width",
                         "alpha_bits": 4, "nibble_order": "low_then_high",
                         "row_rle": "transparent_count, opaque_count, packed alpha; repeat"},
              "known": {"font_dia": [glyph for _, glyph in dia_known],
                         "font_psp": [glyph for _, glyph in psp_known]},
              "blank_sample_indices": safe_sample_indices(args.slots_tsv)}
    report["known"] = {name: [{key: value for key, value in glyph.items() if key != "pixels"}
                               for glyph in glyphs]
                       for name, glyphs in (("font_dia", [x[1] for x in dia_known]),
                                           ("font_psp", [x[1] for x in psp_known]))}
    outputs[4].write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"outputs": {path.name: sha256(path) for path in outputs}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
