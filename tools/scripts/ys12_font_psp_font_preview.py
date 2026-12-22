#!/usr/bin/env python3
"""Render 14px TTF/TTC candidates against the Ys Chronicles font_psp cell."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from io import StringIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SAMPLE = "가각간나다라한글테스"
FONT_SIZE = 14
BITMAP_SIDE = 14
ADVANCE_WIDTH = 16
BASELINE = 12
MARGIN = 10
WORK_SIDE = 36
VIEW_LEFT = MARGIN - 1
VIEW_TOP = MARGIN - 2
VIEW_WIDTH = 19
VIEW_HEIGHT = 18
SCALE = 9
CELL_WIDTH = 190
CELL_HEIGHT = 245


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def quantize_4bpp(value: int) -> int:
    return min(15, max(0, (value + 8) // 17))


def font_metadata(path: Path) -> dict[str, object]:
    raw_header = path.read_bytes()[:12]
    face_count = int.from_bytes(raw_header[8:12], "big") if raw_header.startswith(b"ttcf") else 1
    font = ImageFont.truetype(str(path), FONT_SIZE, index=0)
    family, style = font.getname()
    axes = []
    try:
        for axis in font.get_variation_axes():
            axes.append({key: value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value
                         for key, value in axis.items()})
    except OSError:
        pass
    result = {"file": path.name, "size": path.stat().st_size, "sha256": sha256(path),
              "family": family, "style": style, "full_name": f"{family} {style}".strip(),
              "face_count": face_count, "selected_face": 0, "variation_axes": axes}
    return result


def render_mask(font: ImageFont.FreeTypeFont, character: str) -> tuple[Image.Image, dict[str, object]]:
    mask = Image.new("L", (WORK_SIDE, WORK_SIDE), 0)
    draw = ImageDraw.Draw(mask)
    anchor = (MARGIN + BITMAP_SIDE // 2, MARGIN + BASELINE)
    draw.text(anchor, character, font=font, fill=255, anchor="ms")
    quantized = mask.point(lambda value: quantize_4bpp(value) * 17)
    bbox_abs = quantized.getbbox()
    target = (MARGIN, MARGIN, MARGIN + BITMAP_SIDE, MARGIN + BITMAP_SIDE)
    total = outside = 0
    alpha_sum = 0
    for y in range(WORK_SIDE):
        for x in range(WORK_SIDE):
            value = quantized.getpixel((x, y))
            if value:
                total += 1; alpha_sum += value // 17
                if not (target[0] <= x < target[2] and target[1] <= y < target[3]):
                    outside += 1
    bbox = None if bbox_abs is None else [bbox_abs[0] - MARGIN, bbox_abs[1] - MARGIN,
                                         bbox_abs[2] - MARGIN, bbox_abs[3] - MARGIN]
    advance = font.getlength(character)
    return quantized, {"character": character, "unicode": f"U+{ord(character):04X}",
                       "bbox": bbox, "advance_14px": round(advance, 3),
                       "nonzero_pixels": total, "outside_14x14_pixels": outside,
                       "clipped": outside > 0, "alpha_sum_4bpp": alpha_sum,
                       "placement_x": BITMAP_SIDE // 2, "baseline_y": BASELINE}


def glyph_panel(mask: Image.Image, row: dict[str, object], label_font: ImageFont.ImageFont) -> Image.Image:
    crop = mask.crop((VIEW_LEFT, VIEW_TOP, VIEW_LEFT + VIEW_WIDTH, VIEW_TOP + VIEW_HEIGHT))
    glyph = Image.new("RGB", crop.size, "white")
    glyph.putdata([(255 - value, 255 - value, 255 - value)
                   for value in crop.get_flattened_data()])
    glyph = glyph.resize((VIEW_WIDTH * SCALE, VIEW_HEIGHT * SCALE), Image.Resampling.NEAREST)
    draw = ImageDraw.Draw(glyph)
    tx = (MARGIN - VIEW_LEFT) * SCALE
    ty = (MARGIN - VIEW_TOP) * SCALE
    draw.rectangle((tx, ty, tx + BITMAP_SIDE * SCALE - 1, ty + BITMAP_SIDE * SCALE - 1),
                   outline=(220, 30, 30), width=2)
    draw.line((tx, ty + BASELINE * SCALE, tx + BITMAP_SIDE * SCALE, ty + BASELINE * SCALE),
              fill=(255, 145, 0), width=1)
    draw.line((tx + ADVANCE_WIDTH * SCALE, 0, tx + ADVANCE_WIDTH * SCALE, glyph.height),
              fill=(0, 150, 50), width=2)
    bbox = row["bbox"]
    if bbox:
        draw.rectangle((tx + bbox[0] * SCALE, ty + bbox[1] * SCALE,
                        tx + bbox[2] * SCALE - 1, ty + bbox[3] * SCALE - 1),
                       outline=(30, 90, 230), width=1)
    panel = Image.new("RGB", (CELL_WIDTH, CELL_HEIGHT), "white")
    pd = ImageDraw.Draw(panel)
    pd.text((5, 4), f"{row['character']}  {row['unicode']}", fill="black", font=label_font)
    pd.text((5, 25), f"bbox {row['bbox']}  adv {row['advance_14px']}", fill="black", font=label_font)
    pd.text((5, 46), f"outside {row['outside_14x14_pixels']}  clipped {row['clipped']}",
            fill="black", font=label_font)
    panel.paste(glyph, (5, 72))
    return panel


def font_atlas(title: str, rendered: list[tuple[Image.Image, dict[str, object]]],
               label_font: ImageFont.ImageFont) -> Image.Image:
    canvas = Image.new("RGB", (CELL_WIDTH * len(rendered), CELL_HEIGHT + 34), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((8, 7), title, fill="black", font=label_font)
    for index, (mask, row) in enumerate(rendered):
        panel = glyph_panel(mask, row, label_font)
        canvas.paste(panel, (index * CELL_WIDTH, 34))
        draw.rectangle((index * CELL_WIDTH, 34, (index + 1) * CELL_WIDTH - 1, canvas.height - 1),
                       outline=(150, 150, 150))
    return canvas


def rows_tsv(rows: list[dict[str, object]]) -> str:
    fields = ["font_file", "family", "style", "character", "unicode", "bbox",
              "advance_14px", "nonzero_pixels", "outside_14x14_pixels", "clipped",
              "alpha_sum_4bpp", "placement_x", "baseline_y"]
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        item = dict(row); item["bbox"] = json.dumps(item["bbox"])
        writer.writerow({field: item[field] for field in fields})
    return stream.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fonts", nargs="+", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--label-font", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    label_font = ImageFont.truetype(str(args.label_font), 15)
    metadata, all_rows, atlases = [], [], []
    for path in args.fonts:
        meta = font_metadata(path); metadata.append(meta)
        font = ImageFont.truetype(str(path), FONT_SIZE, index=0)
        rendered = []
        for character in SAMPLE:
            mask, row = render_mask(font, character)
            row.update(font_file=path.name, family=meta["family"], style=meta["style"])
            rendered.append((mask, row)); all_rows.append(row)
        atlas = font_atlas(f"{path.name} | {meta['family']} {meta['style']} | 14px", rendered, label_font)
        output = args.output_dir / f"{path.stem}-font_psp-14px.png"
        if output.exists() and not args.overwrite:
            parser.error(f"output exists: {output} (use --overwrite)")
        atlas.save(output); atlases.append((path.name, atlas, output))
    combined = Image.new("RGB", (max(atlas.width for _, atlas, _ in atlases),
                                 sum(atlas.height for _, atlas, _ in atlases)), "white")
    y = 0
    for _, atlas, _ in atlases:
        combined.paste(atlas, (0, y)); y += atlas.height
    combined_path = args.output_dir / "all-fonts-font_psp-14px-comparison.png"
    report_path, tsv_path = args.output_dir / "font-preview-report.json", args.output_dir / "font-preview-glyphs.tsv"
    for output in (combined_path, report_path, tsv_path):
        if output.exists() and not args.overwrite:
            parser.error(f"output exists: {output} (use --overwrite)")
    combined.save(combined_path)
    summary = []
    for meta in metadata:
        rows = [row for row in all_rows if row["font_file"] == meta["file"]]
        summary.append({"font_file": meta["file"], "clipped_glyph_count": sum(row["clipped"] for row in rows),
                        "outside_pixel_count": sum(row["outside_14x14_pixels"] for row in rows),
                        "average_nonzero_pixels": round(sum(row["nonzero_pixels"] for row in rows) / len(rows), 2),
                        "average_advance_14px": round(sum(row["advance_14px"] for row in rows) / len(rows), 3)})
    report = {"settings": {"font_size_px": FONT_SIZE, "bitmap_side": BITMAP_SIDE,
                           "advance_width": ADVANCE_WIDTH, "baseline_y": BASELINE,
                           "sample": list(SAMPLE), "alpha": "4bpp rounded"},
              "legend": {"red": "14x14 bitmap boundary", "green": "16px advance boundary",
                         "blue": "nonzero pixel bbox", "orange": "baseline"},
              "fonts": metadata, "summary": summary, "glyphs": all_rows}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tsv_path.write_text(rows_tsv(all_rows), encoding="utf-8")
    outputs = [output for _, _, output in atlases] + [combined_path, report_path, tsv_path]
    print(json.dumps({"summary": summary, "outputs": {path.name: sha256(path) for path in outputs}},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
