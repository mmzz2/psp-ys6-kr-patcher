#!/usr/bin/env python3
"""Build a 14px NanumSquareRoundB font_psp for the Ys Chronicles Korean RC1."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    from tools.scripts.ys12_marker8 import decode_marker8, encode_marker8
    from tools.scripts.ys12_ski_font import parse_ski
    from tools.scripts.ys12_ski_glyph_preview import decode_glyph, render_atlas
except ModuleNotFoundError:
    from ys12_marker8 import decode_marker8, encode_marker8
    from ys12_ski_font import parse_ski
    from ys12_ski_glyph_preview import decode_glyph, render_atlas


FIRST_SLOT, GLYPH_COUNT = 1692, 2350
SIDE, ADVANCE, DEFAULT_BASELINE = 14, 16, 11


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def hangul_characters() -> list[str]:
    return [bytes((lead, trail)).decode("euc_kr")
            for lead in range(0xB0, 0xC9) for trail in range(0xA1, 0xFF)]


def render_pixels(font: ImageFont.FreeTypeFont, character: str,
                  baseline: int = DEFAULT_BASELINE) -> tuple[list[list[int]], dict[str, object]]:
    image = Image.new("L", (40, 40), 0)
    draw = ImageDraw.Draw(image)
    margin = 10
    anchor_x, anchor_y = margin + SIDE // 2, margin + baseline
    draw.text((anchor_x, anchor_y), character, font=font, fill=255, anchor="ms")
    quantized = image.point(lambda value: min(15, max(0, (value + 8) // 17)))
    bbox_abs = quantized.getbbox()
    shift_x = shift_y = 0
    if bbox_abs:
        if bbox_abs[2] - bbox_abs[0] > SIDE or bbox_abs[3] - bbox_abs[1] > SIDE:
            raise ValueError(f"glyph itself exceeds 14x14: {character} {bbox_abs}")
        if bbox_abs[0] < margin: shift_x = margin - bbox_abs[0]
        elif bbox_abs[2] > margin + SIDE: shift_x = margin + SIDE - bbox_abs[2]
        if bbox_abs[1] < margin: shift_y = margin - bbox_abs[1]
        elif bbox_abs[3] > margin + SIDE: shift_y = margin + SIDE - bbox_abs[3]
    if abs(shift_x) > 1 or abs(shift_y) > 1:
        raise ValueError(f"glyph requires more than 1px placement correction: {character} "
                         f"shift=({shift_x},{shift_y})")
    if shift_x or shift_y:
        image = Image.new("L", (40, 40), 0); draw = ImageDraw.Draw(image)
        draw.text((anchor_x + shift_x, anchor_y + shift_y), character,
                  font=font, fill=255, anchor="ms")
        quantized = image.point(lambda value: min(15, max(0, (value + 8) // 17)))
        bbox_abs = quantized.getbbox()
    outside = sum(quantized.getpixel((x, y)) != 0
                  for y in range(40) for x in range(40)
                  if not (margin <= x < margin + SIDE and margin <= y < margin + SIDE))
    pixels = [[quantized.getpixel((margin + x, margin + y)) for x in range(SIDE)] for y in range(SIDE)]
    bbox = None if bbox_abs is None else [bbox_abs[0] - margin, bbox_abs[1] - margin,
                                          bbox_abs[2] - margin, bbox_abs[3] - margin]
    return pixels, {"character": character, "unicode": f"U+{ord(character):04X}",
                    "bbox": bbox, "outside_pixels": outside,
                    "placement_shift": [shift_x, shift_y],
                    "baseline_y": baseline,
                    "nonzero_pixels": sum(value != 0 for row in pixels for value in row)}


def choose_baseline(font: ImageFont.FreeTypeFont, characters: list[str]) -> int:
    candidates: list[tuple[int, int, int, int]] = []
    for baseline in range(8, 14):
        adjusted = failures = 0
        for character in characters:
            try:
                _, row = render_pixels(font, character, baseline)
                adjusted += row["placement_shift"] != [0, 0]
            except ValueError:
                failures += 1
        candidates.append((failures, adjusted, abs(baseline - DEFAULT_BASELINE), baseline))
    failures, _, _, baseline = min(candidates)
    if failures:
        raise ValueError(f"no common baseline fits all glyphs within 1px correction; failures={failures}")
    return baseline


def encode_row(row: list[int]) -> tuple[bytes, int]:
    output = bytearray(); packets = 0; x = 0
    while x < SIDE:
        start = x
        while x < SIDE and row[x] == 0: x += 1
        output.append(x - start); packets += 1
        if x == SIDE: break
        start = x
        while x < SIDE and row[x] != 0: x += 1
        values = row[start:x]
        output.append(len(values)); packets += 1
        for index in range(0, len(values), 2):
            low = values[index]
            high = values[index + 1] if index + 1 < len(values) else 0
            output.append(low | (high << 4))
    return bytes(output), packets


def encode_record(pixels: list[list[int]]) -> bytes:
    rows = [encode_row(row) for row in pixels]
    body = bytearray(); table = bytearray()
    for encoded, packets in rows:
        table.extend(struct.pack("<HH", len(body), packets))
        body.extend(encoded)
    # The final byte is the SKI row/RLE format marker. Korean RC1 glyphs use 3.
    record = struct.pack("<IHHII", 0, ADVANCE, SIDE, 0, 0x03000000) + bytes(table) + bytes(body)
    # Every RC1 glyph record and offset is 32-bit aligned. The PSP loader uses
    # word-oriented access, so preserve that invariant for generated records.
    return record + bytes((-len(record)) % 4)


def rebuild_ski(source: bytes, records: list[bytes], preserve_target_region: bool = False) -> bytes:
    parsed = parse_ski(source)
    offsets = list(parsed["offsets"]); data_base = int(parsed["data_base"])
    unique = sorted(parsed["records"])
    replacement = {offsets[FIRST_SLOT + index]: record for index, record in enumerate(records)}
    target_offsets = set(replacement)
    target_budget = sum(int(parsed["records"][offset]["span"]) for offset in target_offsets)
    replacement_size = sum(len(record) for record in records)
    padding = target_budget - replacement_size if preserve_target_region else 0
    if padding < 0:
        raise ValueError(f"replacement glyph records exceed fixed target region by {-padding} bytes")
    last_target_offset = max(target_offsets)
    new_data = bytearray(); new_offsets_by_old: dict[int, int] = {}
    for old_offset in unique:
        new_offsets_by_old[old_offset] = len(new_data)
        start = data_base + old_offset
        span = int(parsed["records"][old_offset]["span"])
        new_data.extend(replacement.get(old_offset, source[start:start + span]))
        if preserve_target_region and old_offset == last_target_offset:
            new_data.extend(bytes(padding))
    new_offsets = [new_offsets_by_old[offset] for offset in offsets]
    header = struct.pack("<H", len(offsets)) + struct.pack(f"<{len(offsets)}I", *new_offsets)
    rebuilt = header + bytes(new_data)
    parse_ski(rebuilt)
    return rebuilt


def build(source_raw: bytes, font_path: Path, font_size: int = 14,
          binary_threshold: int | None = None,
          preserve_target_region: bool = False) -> tuple[bytes, bytes, dict[str, object]]:
    decoded = decode_marker8(source_raw).data
    characters = hangul_characters()
    if len(characters) != GLYPH_COUNT:
        raise ValueError("KS X 1001 Hangul count mismatch")
    font = ImageFont.truetype(str(font_path), font_size)
    baseline = choose_baseline(font, characters)
    rendered = [render_pixels(font, character, baseline) for character in characters]
    outside = [row for _, row in rendered if row["outside_pixels"]]
    if outside:
        raise ValueError(f"{len(outside)} glyphs exceed 14x14; first={outside[0]}")
    if binary_threshold is not None:
        if not 1 <= binary_threshold <= 15:
            raise ValueError("binary threshold must be 1..15")
        rendered = [([[15 if value >= binary_threshold else 0 for value in row]
                      for row in pixels], metadata) for pixels, metadata in rendered]
    records = [encode_record(pixels) for pixels, _ in rendered]
    ski = rebuild_ski(decoded, records, preserve_target_region)
    parsed = parse_ski(ski)
    for index, (pixels, _) in enumerate(rendered):
        slot = FIRST_SLOT + index
        offset = parsed["offsets"][slot]
        record_start = int(parsed["data_base"]) + offset
        span = int(parsed["records"][offset]["span"])
        if offset % 4 or span % 4 or ski[record_start + 15] != 3:
            raise ValueError(f"PSP SKI invariant mismatch at glyph {index}: "
                             f"offset={offset}, span={span}, format={ski[record_start + 15]}")
        decoded_glyph = decode_glyph(ski, parsed, slot)
        if decoded_glyph["pixels"] != pixels or decoded_glyph["advance"] != ADVANCE:
            raise ValueError(f"SKI round-trip mismatch at glyph {index}")
    compressed = encode_marker8(ski)
    if decode_marker8(compressed).data != ski:
        raise ValueError("marker-8 round-trip mismatch")
    if len(compressed) > len(source_raw):
        raise ValueError(f"compressed font exceeds allocation: {len(compressed)} > {len(source_raw)}")
    padded = compressed + bytes(len(source_raw) - len(compressed))
    report = {"font": str(font_path), "font_sha256": sha(font_path.read_bytes()),
              "font_size": font_size, "baseline_y": baseline,
              "binary_threshold": binary_threshold,
              "preserve_target_region": preserve_target_region,
              "source_stored_size": len(source_raw), "source_ski_size": len(decoded),
              "output_ski_size": len(ski), "compressed_stream_size": len(compressed),
              "padded_stored_size": len(padded), "glyph_count": len(rendered),
              "slot_first": FIRST_SLOT, "slot_last": FIRST_SLOT + GLYPH_COUNT - 1,
              "outside_glyph_count": 0, "ski_sha256": sha(ski), "stored_sha256": sha(padded),
              "adjusted_glyph_count": sum(row["placement_shift"] != [0, 0] for _, row in rendered),
              "glyphs": [row for _, row in rendered]}
    return ski, padded, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path); parser.add_argument("font", type=Path)
    parser.add_argument("output_dir", type=Path); parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--font-size", type=int, default=14)
    parser.add_argument("--binary-threshold", type=int)
    parser.add_argument("--preserve-target-region", action="store_true")
    args = parser.parse_args(); args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs = [args.output_dir / "font_psp.ski", args.output_dir / "font_psp._sk",
               args.output_dir / "font-psp-build-report.json",
               args.output_dir / "font-psp-boundary-audit.png"]
    if not args.overwrite and any(path.exists() for path in outputs):
        parser.error("output exists (use --overwrite)")
    if not 6 <= args.font_size <= 32: parser.error("font size must be 6..32")
    ski, stored, report = build(args.source.read_bytes(), args.font, args.font_size,
                                args.binary_threshold, args.preserve_target_region)
    outputs[0].write_bytes(ski); outputs[1].write_bytes(stored)
    outputs[2].write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    parsed = parse_ski(ski)
    ranked = sorted(range(GLYPH_COUNT),
                    key=lambda index: (report["glyphs"][index]["placement_shift"] != [0, 0],
                                       report["glyphs"][index]["nonzero_pixels"]), reverse=True)[:10]
    entries = [(report["glyphs"][index]["character"],
                decode_glyph(ski, parsed, FIRST_SLOT + index)) for index in ranked]
    label_font = ImageFont.truetype(str(args.font), 16)
    render_atlas("font_psp boundary/complexity audit", entries, label_font).save(outputs[3])
    print(json.dumps({key: value for key, value in report.items() if key != "glyphs"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
