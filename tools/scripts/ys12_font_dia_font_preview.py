#!/usr/bin/env python3
"""Render 11px font candidates against the Ys Chronicles font_dia cell."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from io import StringIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SAMPLE = "가각간나다라한글테스"
FONT_SIZE, SIDE, ADVANCE = 11, 11, 13
MARGIN, WORK_SIDE, SCALE = 9, 32, 11
CELL_WIDTH, CELL_HEIGHT = 174, 226


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def metadata(path: Path) -> dict[str, object]:
    header = path.read_bytes()[:12]
    faces = int.from_bytes(header[8:12], "big") if header.startswith(b"ttcf") else 1
    font = ImageFont.truetype(str(path), FONT_SIZE, index=0)
    family, style = font.getname(); axes = []
    try:
        for axis in font.get_variation_axes():
            axes.append({key: value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value
                         for key, value in axis.items()})
    except OSError:
        pass
    return {"file": path.name, "size": path.stat().st_size, "sha256": sha256(path),
            "family": family, "style": style, "face_count": faces,
            "selected_face": 0, "variation_axes": axes}


def render(font: ImageFont.FreeTypeFont, character: str, baseline: int) -> tuple[Image.Image, dict[str, object]]:
    mask = Image.new("L", (WORK_SIDE, WORK_SIDE), 0); draw = ImageDraw.Draw(mask)
    draw.text((MARGIN + SIDE // 2, MARGIN + baseline), character,
              font=font, fill=255, anchor="ms")
    quantized = mask.point(lambda value: min(15, max(0, (value + 8) // 17)))
    bbox_abs = quantized.getbbox(); target = (MARGIN, MARGIN, MARGIN + SIDE, MARGIN + SIDE)
    outside = total = alpha_sum = 0
    for y in range(WORK_SIDE):
        for x in range(WORK_SIDE):
            value = quantized.getpixel((x, y))
            if value:
                total += 1; alpha_sum += value
                if not (target[0] <= x < target[2] and target[1] <= y < target[3]): outside += 1
    bbox = None if bbox_abs is None else [bbox_abs[0] - MARGIN, bbox_abs[1] - MARGIN,
                                          bbox_abs[2] - MARGIN, bbox_abs[3] - MARGIN]
    return quantized, {"character": character, "unicode": f"U+{ord(character):04X}",
                       "bbox": bbox, "baseline_y": baseline,
                       "advance_11px": round(font.getlength(character), 3),
                       "nonzero_pixels": total, "outside_11x11_pixels": outside,
                       "clipped": outside > 0, "alpha_sum_4bpp": alpha_sum}


def choose_baseline(font: ImageFont.FreeTypeFont) -> int:
    candidates = []
    for baseline in range(6, 12):
        rows = [render(font, character, baseline)[1] for character in SAMPLE]
        candidates.append((sum(row["outside_11x11_pixels"] for row in rows),
                           sum(row["clipped"] for row in rows), abs(baseline - 9), baseline))
    return min(candidates)[3]


def panel(mask: Image.Image, row: dict[str, object], label_font) -> Image.Image:
    view_left, view_top, view_side = MARGIN - 1, MARGIN - 2, 15
    crop = mask.crop((view_left, view_top, view_left + view_side, view_top + view_side))
    image = Image.new("RGB", crop.size, "white")
    image.putdata([(255 - value * 17,) * 3 for value in crop.get_flattened_data()])
    image = image.resize((view_side * SCALE, view_side * SCALE), Image.Resampling.NEAREST)
    draw = ImageDraw.Draw(image); tx, ty = SCALE, 2 * SCALE
    draw.rectangle((tx, ty, tx + SIDE * SCALE - 1, ty + SIDE * SCALE - 1),
                   outline=(220, 30, 30), width=2)
    draw.line((tx + ADVANCE * SCALE, 0, tx + ADVANCE * SCALE, image.height),
              fill=(0, 150, 50), width=2)
    draw.line((tx, ty + row["baseline_y"] * SCALE, tx + SIDE * SCALE,
               ty + row["baseline_y"] * SCALE), fill=(255, 145, 0), width=1)
    if row["bbox"]:
        b = row["bbox"]
        draw.rectangle((tx + b[0] * SCALE, ty + b[1] * SCALE,
                        tx + b[2] * SCALE - 1, ty + b[3] * SCALE - 1),
                       outline=(30, 90, 230), width=1)
    result = Image.new("RGB", (CELL_WIDTH, CELL_HEIGHT), "white"); pd = ImageDraw.Draw(result)
    pd.text((5, 4), f"{row['character']} {row['unicode']}", fill="black", font=label_font)
    pd.text((5, 24), f"bbox {row['bbox']} adv {row['advance_11px']}", fill="black", font=label_font)
    pd.text((5, 44), f"outside {row['outside_11x11_pixels']} clipped {row['clipped']}",
            fill="black", font=label_font)
    result.paste(image, (5, 63)); return result


def atlas(title: str, rendered, label_font) -> Image.Image:
    output = Image.new("RGB", (CELL_WIDTH * len(rendered), CELL_HEIGHT + 32), "white")
    draw = ImageDraw.Draw(output); draw.text((7, 6), title, fill="black", font=label_font)
    for index, item in enumerate(rendered):
        output.paste(panel(*item, label_font), (index * CELL_WIDTH, 32))
        draw.rectangle((index * CELL_WIDTH, 32, (index + 1) * CELL_WIDTH - 1, output.height - 1),
                       outline=(150, 150, 150))
    return output


def tsv(rows: list[dict[str, object]]) -> str:
    fields = ["font_file", "family", "style", "character", "unicode", "bbox", "baseline_y",
              "advance_11px", "nonzero_pixels", "outside_11x11_pixels", "clipped", "alpha_sum_4bpp"]
    stream = StringIO(newline=""); writer = csv.DictWriter(stream, fields, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        item = dict(row); item["bbox"] = json.dumps(item["bbox"])
        writer.writerow({field: item[field] for field in fields})
    return stream.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fonts", nargs="+", type=Path); parser.add_argument("output_dir", type=Path)
    parser.add_argument("--label-font", type=Path, required=True); parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(); args.output_dir.mkdir(parents=True, exist_ok=True)
    label_font = ImageFont.truetype(str(args.label_font), 14)
    metas, all_rows, atlases, outputs = [], [], [], []
    for path in args.fonts:
        meta = metadata(path); metas.append(meta); font = ImageFont.truetype(str(path), FONT_SIZE, index=0)
        baseline = choose_baseline(font); rendered = []
        for character in SAMPLE:
            mask, row = render(font, character, baseline)
            row.update(font_file=path.name, family=meta["family"], style=meta["style"])
            rendered.append((mask, row)); all_rows.append(row)
        image = atlas(f"{path.name} | {meta['family']} {meta['style']} | 11px | baseline {baseline}", rendered, label_font)
        output = args.output_dir / f"{path.stem}-font_dia-11px.png"
        if output.exists() and not args.overwrite: parser.error(f"output exists: {output}")
        image.save(output); outputs.append(output); atlases.append(image)
    combined = Image.new("RGB", (max(image.width for image in atlases), sum(image.height for image in atlases)), "white")
    y = 0
    for image in atlases: combined.paste(image, (0, y)); y += image.height
    combined_path = args.output_dir / "all-fonts-font_dia-11px-comparison.png"
    report_path = args.output_dir / "font-dia-preview-report.json"
    tsv_path = args.output_dir / "font-dia-preview-glyphs.tsv"
    summary = []
    for meta in metas:
        rows = [row for row in all_rows if row["font_file"] == meta["file"]]
        summary.append({"font_file": meta["file"], "baseline_y": rows[0]["baseline_y"],
                        "clipped_glyph_count": sum(row["clipped"] for row in rows),
                        "outside_pixel_count": sum(row["outside_11x11_pixels"] for row in rows),
                        "average_nonzero_pixels": round(sum(row["nonzero_pixels"] for row in rows)/len(rows), 2),
                        "average_advance_11px": round(sum(row["advance_11px"] for row in rows)/len(rows), 3)})
    combined.save(combined_path)
    report = {"settings": {"font_size_px": FONT_SIZE, "bitmap_side": SIDE, "advance_width": ADVANCE,
                           "sample": list(SAMPLE), "alpha": "4bpp rounded"},
              "legend": {"red": "11x11", "green": "13px advance", "blue": "bbox", "orange": "baseline"},
              "fonts": metas, "summary": summary, "glyphs": all_rows}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    tsv_path.write_text(tsv(all_rows), encoding="utf-8")
    outputs += [combined_path, report_path, tsv_path]
    print(json.dumps({"summary": summary, "outputs": {p.name: sha256(p) for p in outputs}}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__": raise SystemExit(main())
