#!/usr/bin/env python3
"""Build an 11px NanumSquareRoundB font_dia for the Ys Chronicles Korean RC1."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    from tools.scripts.ys12_font_psp_build import hangul_characters
    from tools.scripts.ys12_marker8 import decode_marker8, encode_marker8
    from tools.scripts.ys12_ski_font import parse_ski
    from tools.scripts.ys12_ski_glyph_preview import decode_glyph, render_atlas
except ModuleNotFoundError:
    from ys12_font_psp_build import hangul_characters
    from ys12_marker8 import decode_marker8, encode_marker8
    from ys12_ski_font import parse_ski
    from ys12_ski_glyph_preview import decode_glyph, render_atlas


FIRST_SLOT, GLYPH_COUNT = 1692, 2350
SIDE, ADVANCE, DEFAULT_BASELINE = 11, 13, 9


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def render_pixels(font: ImageFont.FreeTypeFont, character: str, baseline: int,
                  allow_overflow: bool = False) -> tuple[list[list[int]], dict[str, object]]:
    margin = 9; image = Image.new("L", (36, 36), 0); draw = ImageDraw.Draw(image)
    anchor_x, anchor_y = margin + SIDE // 2, margin + baseline
    draw.text((anchor_x, anchor_y), character, font=font, fill=255, anchor="ms")
    quantized = image.point(lambda value: min(15, max(0, (value + 8) // 17)))
    bbox_abs = quantized.getbbox(); shift_x = shift_y = 0
    if bbox_abs:
        width, height = bbox_abs[2] - bbox_abs[0], bbox_abs[3] - bbox_abs[1]
        if width > SIDE or height > SIDE:
            if not allow_overflow or width > SIDE + 1 or height > SIDE + 1:
                raise ValueError(f"glyph itself exceeds 11x11: {character} {bbox_abs}")
        if width <= SIDE:
            if bbox_abs[0] < margin: shift_x = margin - bbox_abs[0]
            elif bbox_abs[2] > margin + SIDE: shift_x = margin + SIDE - bbox_abs[2]
        if height <= SIDE:
            if bbox_abs[1] < margin: shift_y = margin - bbox_abs[1]
            elif bbox_abs[3] > margin + SIDE: shift_y = margin + SIDE - bbox_abs[3]
    if abs(shift_x) > 1 or abs(shift_y) > 1:
        raise ValueError(f"glyph requires more than 1px correction: {character} shift=({shift_x},{shift_y})")
    if shift_x or shift_y:
        image = Image.new("L", (36, 36), 0); draw = ImageDraw.Draw(image)
        draw.text((anchor_x + shift_x, anchor_y + shift_y), character, font=font, fill=255, anchor="ms")
        quantized = image.point(lambda value: min(15, max(0, (value + 8) // 17)))
        bbox_abs = quantized.getbbox()
    outside_points = [(x, y, quantized.getpixel((x, y))) for y in range(36) for x in range(36)
                      if not (margin <= x < margin + SIDE and margin <= y < margin + SIDE)]
    outside_values = [value for _, _, value in outside_points]
    outside = sum(value != 0 for value in outside_values)
    clipped_edges = sorted({edge for x, y, value in outside_points if value for edge, hit in (
        ("left", x < margin), ("right", x >= margin + SIDE),
        ("top", y < margin), ("bottom", y >= margin + SIDE)) if hit})
    pixels = [[quantized.getpixel((margin + x, margin + y)) for x in range(SIDE)] for y in range(SIDE)]
    bbox = None if bbox_abs is None else [bbox_abs[0]-margin, bbox_abs[1]-margin,
                                          bbox_abs[2]-margin, bbox_abs[3]-margin]
    return pixels, {"character": character, "unicode": f"U+{ord(character):04X}", "bbox": bbox,
                    "baseline_y": baseline, "placement_shift": [shift_x, shift_y],
                    "outside_pixels": outside, "outside_alpha_sum": sum(outside_values),
                    "clipped": outside != 0, "clipped_edges": clipped_edges,
                    "nonzero_pixels": sum(value != 0 for row in pixels for value in row)}


def choose_baseline(font: ImageFont.FreeTypeFont, characters: list[str],
                    allow_overflow: bool = False) -> int:
    candidates = []
    for baseline in range(6, 11):
        adjusted = failures = outside_alpha = outside_pixels = 0
        for character in characters:
            try:
                _, row = render_pixels(font, character, baseline, allow_overflow)
                adjusted += row["placement_shift"] != [0, 0]
                outside_alpha += int(row["outside_alpha_sum"])
                outside_pixels += int(row["outside_pixels"])
            except ValueError: failures += 1
        candidates.append((failures, outside_alpha, outside_pixels, adjusted,
                           abs(baseline - DEFAULT_BASELINE), baseline))
    failures, _, _, _, _, baseline = min(candidates)
    if failures: raise ValueError(f"no common baseline fits all glyphs; failures={failures}")
    return baseline


def encode_row(row: list[int]) -> tuple[bytes, int]:
    output = bytearray(); packets = 0; x = 0
    while x < SIDE:
        start = x
        while x < SIDE and row[x] == 0: x += 1
        output.append(x-start); packets += 1
        if x == SIDE: break
        start = x
        while x < SIDE and row[x] != 0: x += 1
        values = row[start:x]; output.append(len(values)); packets += 1
        for index in range(0, len(values), 2):
            output.append(values[index] | ((values[index+1] if index+1 < len(values) else 0) << 4))
    return bytes(output), packets


def encode_record(pixels: list[list[int]]) -> bytes:
    rows = [encode_row(row) for row in pixels]; table = bytearray(); body = bytearray()
    for encoded, packets in rows:
        table.extend(struct.pack("<HH", len(body), packets)); body.extend(encoded)
    record = struct.pack("<IHHII", 0, ADVANCE, SIDE, 0, 0x03000000) + bytes(table) + bytes(body)
    return record + bytes((-len(record)) % 4)


def rebuild_ski(source: bytes, records: list[bytes]) -> bytes:
    parsed = parse_ski(source); offsets = list(parsed["offsets"]); data_base = int(parsed["data_base"])
    replacements = {offsets[FIRST_SLOT+i]: record for i, record in enumerate(records)}
    new_data = bytearray(); remap = {}
    for old_offset in sorted(parsed["records"]):
        remap[old_offset] = len(new_data); start = data_base + old_offset
        span = int(parsed["records"][old_offset]["span"])
        new_data.extend(replacements.get(old_offset, source[start:start+span]))
    new_offsets = [remap[offset] for offset in offsets]
    result = struct.pack("<H", len(offsets)) + struct.pack(f"<{len(offsets)}I", *new_offsets) + bytes(new_data)
    parse_ski(result); return result


def build(source_raw: bytes, font_path: Path, font_size: int = 11,
          allow_overflow: bool = False) -> tuple[bytes, bytes, dict[str, object]]:
    source_ski = decode_marker8(source_raw).data; characters = hangul_characters()
    font = ImageFont.truetype(str(font_path), font_size, index=0)
    baseline = choose_baseline(font, characters, allow_overflow)
    rendered = [render_pixels(font, character, baseline, allow_overflow) for character in characters]
    outside = [row for _, row in rendered if row["outside_pixels"]]
    if outside and not allow_overflow:
        raise ValueError(f"{len(outside)} glyphs remain outside 11x11; first={outside[0]}")
    ski = rebuild_ski(source_ski, [encode_record(pixels) for pixels, _ in rendered]); parsed = parse_ski(ski)
    for index, (pixels, _) in enumerate(rendered):
        slot = FIRST_SLOT + index; offset = parsed["offsets"][slot]
        start = int(parsed["data_base"]) + offset; span = int(parsed["records"][offset]["span"])
        if offset % 4 or span % 4 or ski[start+15] != 3:
            raise ValueError(f"PSP SKI invariant mismatch at {index}: offset={offset}, span={span}, format={ski[start+15]}")
        glyph = decode_glyph(ski, parsed, slot)
        if glyph["pixels"] != pixels or glyph["advance"] != ADVANCE or glyph["side"] != SIDE:
            raise ValueError(f"SKI round-trip mismatch at glyph {index}")
    compressed = encode_marker8(ski)
    if decode_marker8(compressed).data != ski: raise ValueError("marker-8 round-trip mismatch")
    if len(compressed) > len(source_raw):
        raise ValueError(f"compressed font exceeds allocation: {len(compressed)} > {len(source_raw)}")
    stored = compressed + bytes(len(source_raw)-len(compressed))
    report = {"font": str(font_path), "font_sha256": sha(font_path.read_bytes()), "font_size": font_size,
              "baseline_y": baseline, "source_stored_size": len(source_raw), "source_ski_size": len(source_ski),
              "output_ski_size": len(ski), "compressed_stream_size": len(compressed),
              "padded_stored_size": len(stored), "glyph_count": len(rendered), "slot_first": FIRST_SLOT,
              "slot_last": FIRST_SLOT+GLYPH_COUNT-1, "outside_glyph_count": len(outside),
              "allow_overflow": allow_overflow, "clipped_glyph_count": len(outside),
              "clipped_pixel_count": sum(int(row["outside_pixels"]) for row in outside),
              "clipped_alpha_sum": sum(int(row["outside_alpha_sum"]) for row in outside),
              "adjusted_glyph_count": sum(row["placement_shift"] != [0,0] for _, row in rendered),
              "ski_sha256": sha(ski), "stored_sha256": sha(stored), "glyphs": [row for _, row in rendered]}
    return ski, stored, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path); parser.add_argument("font", type=Path)
    parser.add_argument("output_dir", type=Path); parser.add_argument("--font-size", type=int, default=11)
    parser.add_argument("--allow-overflow", action="store_true")
    parser.add_argument("--overwrite", action="store_true"); args = parser.parse_args()
    outputs = [args.output_dir/"font_dia.ski", args.output_dir/"font_dia._sk",
               args.output_dir/"font-dia-build-report.json", args.output_dir/"font-dia-boundary-audit.png"]
    if not args.overwrite and any(path.exists() for path in outputs): parser.error("output exists (use --overwrite)")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    ski, stored, report = build(args.source.read_bytes(), args.font, args.font_size, args.allow_overflow)
    outputs[0].write_bytes(ski); outputs[1].write_bytes(stored)
    outputs[2].write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    parsed = parse_ski(ski); ranked = sorted(range(GLYPH_COUNT), key=lambda i:(report["glyphs"][i]["outside_alpha_sum"], report["glyphs"][i]["outside_pixels"], report["glyphs"][i]["nonzero_pixels"]), reverse=True)[:10]
    entries = [(report["glyphs"][i]["character"], decode_glyph(ski, parsed, FIRST_SLOT+i)) for i in ranked]
    render_atlas("font_dia boundary/complexity audit", entries, ImageFont.truetype(str(args.font), 15)).save(outputs[3])
    print(json.dumps({key:value for key,value in report.items() if key!="glyphs"}, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__": raise SystemExit(main())
