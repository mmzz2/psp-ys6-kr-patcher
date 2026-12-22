#!/usr/bin/env python3
"""GUI for replacing font_psp and font_dia in the Korean Ys Chronicles RC1 ISO."""
from __future__ import annotations

import json
import hashlib
import os
import queue
import tempfile
import threading
import traceback
from pathlib import Path
import sys

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from PIL import Image, ImageDraw, ImageFont, ImageTk

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.scripts.iso9660_info import SECTOR_SIZE, find_record
from tools.scripts.ys6_iso_patch import sha256_file
from tools.scripts.ys12_font_combined_iso_patch import ISO_SHA256, patch_both
from tools.scripts.ys12_supported_rom_profiles import (add_profile, analyze_iso,
    find_profile, load_profiles, remove_profile, save_profiles)
from tools.scripts.ys12_font_psp_build import (SIDE as PSP_SIDE, build as build_psp,
    choose_baseline as choose_psp_baseline, hangul_characters, render_pixels as render_psp_pixels)
from tools.scripts.ys12_font_dia_build import (FIRST_SLOT as DIA_FIRST_SLOT, SIDE as DIA_SIDE, build as build_dia,
    choose_baseline as choose_dia_baseline, render_pixels as render_dia_pixels)
from tools.scripts.ys12_font_psp_iso_patch import ENTRY_SIZE as PSP_ENTRY_SIZE, INTERNAL_PATH as PSP_INTERNAL_PATH
from tools.scripts.ys12_font_dia_iso_patch import ENTRY_SIZE as DIA_ENTRY_SIZE, INTERNAL_PATH as DIA_INTERNAL_PATH


SAMPLE = "가각간닭한글폰트확인"
FONT_EXTENSIONS = {".ttf", ".ttc", ".otf"}
WORK_DIR = ROOT / ".work" / "ys12-font-gui"
SETTINGS_PATH = WORK_DIR / "settings.json"
PROFILES_PATH = WORK_DIR / "supported-roms.json"
SETTING_KEYS = ("source", "output", "psp_font", "psp_size", "dia_font", "dia_size")


def default_settings() -> dict[str, str]:
    font = ROOT / "fonts" / "NanumSquareRoundB.ttf"
    font_value = str(font) if font.exists() else ""
    return {"source": "", "output": "", "psp_font": font_value, "psp_size": "14",
            "dia_font": font_value, "dia_size": "11"}


def load_settings(path: Path = SETTINGS_PATH) -> dict[str, str]:
    defaults = default_settings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return defaults
    except (OSError, json.JSONDecodeError, UnicodeError):
        return defaults
    result = defaults.copy()
    for key in SETTING_KEYS:
        value = raw.get(key)
        if isinstance(value, (str, int)):
            result[key] = str(value)
    for key, label in (("psp_size", "font_psp"), ("dia_size", "font_dia")):
        try:
            parse_font_size(result[key], label)
        except ValueError:
            result[key] = defaults[key]
    return result


def save_settings(values: dict[str, str], path: Path = SETTINGS_PATH) -> None:
    payload = {key: str(values.get(key, "")) for key in SETTING_KEYS}
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.stem}-", suffix=".tmp",
                                                   dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def browse_initial_directory(primary: str, *fallbacks: str) -> Path:
    for value in (primary, *fallbacks):
        if not value.strip():
            continue
        candidate = Path(value.strip()).expanduser()
        if candidate.is_dir():
            return candidate.resolve()
        if candidate.is_file() or candidate.parent.is_dir():
            return candidate.parent.resolve()
    return ROOT


def load_supported_profiles(path: Path = PROFILES_PATH) -> tuple[list[dict[str, object]], list[str]]:
    profiles, errors = load_profiles(path)
    if errors:
        try:
            WORK_DIR.mkdir(parents=True, exist_ok=True)
            (WORK_DIR / "supported-roms-error.log").write_text("\n".join(errors) + "\n", encoding="utf-8")
        except OSError:
            pass
    return profiles, errors


def parse_font_size(value: str, label: str) -> int:
    try:
        size = int(value.strip())
    except ValueError as exc:
        raise ValueError(f"{label} 크기는 정수여야 합니다.") from exc
    if not 6 <= size <= 32:
        raise ValueError(f"{label} 크기는 6~32 범위여야 합니다.")
    return size


def validate_font(path: Path, label: str) -> None:
    if not path.is_file() or path.suffix.lower() not in FONT_EXTENSIONS:
        raise ValueError(f"{label}에 유효한 TTF/TTC/OTF 파일을 선택해 주세요.")


def validate_paths(source: Path, output: Path, psp_font: Path, dia_font: Path) -> None:
    if not source.is_file() or source.suffix.lower() != ".iso":
        raise ValueError("한글 패치 ROM(source)에 ISO 파일을 선택해 주세요.")
    if source.resolve() == output.resolve():
        raise ValueError("source와 output은 같은 경로일 수 없습니다.")
    if not output.name or output.suffix.lower() != ".iso":
        raise ValueError("output은 .iso 파일 경로여야 합니다.")
    validate_font(psp_font, "font_psp")
    validate_font(dia_font, "font_dia")


def suggested_output(source: Path) -> Path:
    return source.with_name(f"{source.stem} - custom fonts.iso")


def read_iso_entry(iso: Path, internal_path: str, expected_size: int) -> bytes:
    record = find_record(iso, internal_path)
    if record.data_length != expected_size:
        raise ValueError(f"{internal_path} 크기가 지원 대상 RC1과 다릅니다.")
    with iso.open("rb") as stream:
        stream.seek(record.extent_lba * SECTOR_SIZE)
        data = stream.read(record.data_length)
    if len(data) != expected_size:
        raise OSError(f"ISO에서 {internal_path}를 끝까지 읽지 못했습니다.")
    return data


def verify_profile_resource(data: bytes, resource: dict[str, object], name: str) -> None:
    actual = hashlib.sha256(data).hexdigest().upper()
    if actual != resource["sha256"]:
        raise ValueError(f"source ISO의 {name} SHA-256이 지원 프로필과 다릅니다.")


def inspection_cache_key(font_path: Path, font_size: int) -> tuple[str, int]:
    return str(font_path.resolve()), font_size


def inspect_dia_glyphs(font_path: Path, font_size: int) -> dict[str, object]:
    font = ImageFont.truetype(str(font_path), font_size, index=0)
    family, style = font.getname()
    characters = hangul_characters()
    baseline = choose_dia_baseline(font, characters, True)
    rows = []
    for index, character in enumerate(characters):
        _, metadata = render_dia_pixels(font, character, baseline, True)
        rows.append({**metadata, "index": index, "slot": DIA_FIRST_SLOT + index})
    clipped = sorted((row for row in rows if row["clipped"]),
                     key=lambda row: (int(row["outside_alpha_sum"]),
                                      int(row["outside_pixels"]), -int(row["slot"])), reverse=True)
    return {"kind": "font_dia", "font": str(font_path), "family": family, "style": style,
            "font_size": font_size, "side": DIA_SIDE, "baseline_y": baseline,
            "glyph_count": len(rows), "clipped_glyph_count": len(clipped),
            "clipped_pixel_count": sum(int(row["outside_pixels"]) for row in clipped),
            "clipped_alpha_sum": sum(int(row["outside_alpha_sum"]) for row in clipped),
            "clipped_glyphs": clipped, "cache_key": list(inspection_cache_key(font_path, font_size))}


def preview_image(kind: str, font_path: Path, font_size: int) -> tuple[Image.Image, dict[str, object]]:
    if kind == "font_psp":
        side, choose, render = PSP_SIDE, choose_psp_baseline, render_psp_pixels
    elif kind == "font_dia":
        side, choose, render = DIA_SIDE, choose_dia_baseline, render_dia_pixels
    else:
        raise ValueError(f"알 수 없는 폰트 리소스: {kind}")
    font = ImageFont.truetype(str(font_path), font_size, index=0)
    family, style = font.getname()
    allow_overflow = kind == "font_dia"
    characters = hangul_characters()
    inspection = inspect_dia_glyphs(font_path, font_size) if allow_overflow else None
    baseline = int(inspection["baseline_y"]) if inspection else choose(font, characters)
    rendered = [render(font, character, baseline, allow_overflow) if allow_overflow
                else render(font, character, baseline) for character in SAMPLE]
    scale, panel_width, top = 7, 110, 64
    canvas = Image.new("RGB", (panel_width * len(rendered), 190), "white")
    draw = ImageDraw.Draw(canvas)
    label_font = ImageFont.truetype(str(font_path), 12, index=0)
    draw.text((7, 5), f"{kind} | {family} {style} | {font_size}px | baseline y={baseline}", fill="black", font=label_font)
    glyph_rows = []
    for index, (pixels, metadata) in enumerate(rendered):
        left = index * panel_width
        glyph = Image.new("L", (side, side), 255)
        glyph.putdata([255 - value * 17 for row in pixels for value in row])
        glyph = glyph.convert("RGB").resize((side * scale, side * scale), Image.Resampling.NEAREST)
        x0, y0 = left + 7, top
        canvas.paste(glyph, (x0, y0))
        draw.rectangle((left, 34, left + panel_width - 1, 189), outline="#AAAAAA")
        draw.text((left + 6, 39), f"{metadata['character']} U+{ord(metadata['character']):04X}", fill="black", font=label_font)
        draw.rectangle((x0, y0, x0 + side * scale - 1, y0 + side * scale - 1), outline="#DC1E1E", width=2)
        bbox = metadata["bbox"]
        if bbox:
            draw.rectangle((x0 + bbox[0] * scale, y0 + bbox[1] * scale,
                            x0 + bbox[2] * scale - 1, y0 + bbox[3] * scale - 1), outline="#1E5AE6")
        draw.line((x0, y0 + baseline * scale, x0 + side * scale, y0 + baseline * scale), fill="#FF9100")
        glyph_rows.append(metadata)
    report = {"kind": kind, "font": str(font_path), "family": family, "style": style,
              "font_size": font_size, "side": side, "baseline_y": baseline,
              "glyph_count": len(characters),
              "sample": SAMPLE, "glyphs": glyph_rows,
              "allow_overflow": allow_overflow,
              "clipped_sample_count": sum(int(row["outside_pixels"] != 0) for row in glyph_rows),
              "clipped_glyph_count": int(inspection["clipped_glyph_count"]) if inspection else 0,
              "clipped_pixel_count": int(inspection["clipped_pixel_count"]) if inspection else 0,
              "clipped_alpha_sum": int(inspection["clipped_alpha_sum"]) if inspection else 0,
              "clipped_glyphs": inspection["clipped_glyphs"] if inspection else [],
              "cache_key": inspection["cache_key"] if inspection else None,
              "legend": {"red": "cell", "blue": "bbox", "orange": "baseline"}}
    return canvas, report


def build_output(source: Path, output: Path, psp_font: Path, psp_size: int,
                 dia_font: Path, dia_size: int, work_dir: Path = WORK_DIR,
                 profiles_path: Path = PROFILES_PATH) -> dict[str, object]:
    work_dir.mkdir(parents=True, exist_ok=True)
    actual_hash = sha256_file(source)
    profiles, errors = load_supported_profiles(profiles_path)
    profile = find_profile(profiles, actual_hash)
    if profile is None:
        raise ValueError(f"등록되지 않은 source ISO입니다. ROM 정보/등록을 사용해 주세요. SHA-256: {actual_hash}")
    psp_resource, dia_resource = profile["resources"]["font_psp"], profile["resources"]["font_dia"]
    psp_source = read_iso_entry(source, str(psp_resource["internal_path"]), int(psp_resource["logical_size"]))
    dia_source = read_iso_entry(source, str(dia_resource["internal_path"]), int(dia_resource["logical_size"]))
    for name, data, resource in (("font_psp", psp_source, psp_resource),
                                 ("font_dia", dia_source, dia_resource)):
        verify_profile_resource(data, resource, name)
    psp_ski, psp_stored, psp_report = build_psp(psp_source, psp_font, psp_size)
    dia_ski, dia_stored, dia_report = build_dia(dia_source, dia_font, dia_size, allow_overflow=True)
    for name, ski, stored, report in (("font_psp", psp_ski, psp_stored, psp_report),
                                      ("font_dia", dia_ski, dia_stored, dia_report)):
        directory = work_dir / name
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{name}.ski").write_bytes(ski)
        (directory / f"{name}._sk").write_bytes(stored)
        (directory / "build-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{output.stem}-", suffix=".tmp.iso", dir=output.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    temporary.unlink()
    try:
        iso_report = patch_both(source, psp_stored, dia_stored, temporary, profile=profile)
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    result = {"valid": True, "profile": profile["name"], "profile_load_errors": errors,
              "fonts": {"font_psp": psp_report, "font_dia": dia_report},
              "iso": {**iso_report, "output": str(output)}}
    (work_dir / "gui-build-report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


class Ys12FontPatcherApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Ys I·II Chronicles 한글 폰트 패처")
        self.root.minsize(960, 690)
        saved = load_settings()
        self.source, self.output = tk.StringVar(value=saved["source"]), tk.StringVar(value=saved["output"])
        self.psp_font, self.dia_font = tk.StringVar(value=saved["psp_font"]), tk.StringVar(value=saved["dia_font"])
        self.psp_size, self.dia_size = tk.StringVar(value=saved["psp_size"]), tk.StringVar(value=saved["dia_size"])
        self.status = tk.StringVar(value="준비")
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.busy = False
        self.preview_photo: ImageTk.PhotoImage | None = None
        self.dia_inspection_cache: tuple[tuple[str, int], dict[str, object]] | None = None
        self.widgets: list[tk.Widget] = []
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _path_row(self, parent, row: int, label: str, variable: tk.StringVar, command) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4)
        entry = ttk.Entry(parent, textvariable=variable)
        entry.grid(row=row, column=1, sticky="ew", padx=8)
        entry.bind("<FocusOut>", lambda _event: self._save_settings())
        button = ttk.Button(parent, text="찾아보기", command=command)
        button.grid(row=row, column=2)
        self.widgets.extend((entry, button))

    def _font_box(self, parent, row: int, title: str, font_var: tk.StringVar,
                  size_var: tk.StringVar, choose_command, preview_command,
                  list_command=None) -> None:
        box = ttk.LabelFrame(parent, text=title, padding=8)
        box.grid(row=row, column=0, columnspan=3, sticky="ew", pady=6)
        self._path_row(box, 0, "폰트 파일", font_var, choose_command)
        ttk.Label(box, text="폰트 크기").grid(row=1, column=0, sticky="w", pady=4)
        size_entry = ttk.Entry(box, textvariable=size_var, width=8)
        size_entry.grid(row=1, column=1, sticky="w", padx=8)
        size_entry.bind("<FocusOut>", lambda _event: self._save_settings())
        buttons = ttk.Frame(box); buttons.grid(row=1, column=2)
        preview_button = ttk.Button(buttons, text=f"{title} 글리프 확인", command=preview_command)
        preview_button.pack(side="left")
        self.widgets.extend((size_entry, preview_button))
        if list_command is not None:
            list_button = ttk.Button(buttons, text="잘린 글자 목록", command=list_command)
            list_button.pack(side="left", padx=(6, 0)); self.widgets.append(list_button)
        box.columnconfigure(1, weight=1)

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill="both", expand=True)
        self._path_row(frame, 0, "한글 패치 ROM (source)", self.source, self._choose_source)
        self._path_row(frame, 1, "출력 ROM (output)", self.output, self._choose_output)
        rom_buttons = ttk.Frame(frame); rom_buttons.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 2))
        info_button = ttk.Button(rom_buttons, text="ROM 정보/등록", command=self._rom_info)
        list_button = ttk.Button(rom_buttons, text="지원 ROM 목록", command=self._show_profiles)
        info_button.pack(side="left"); list_button.pack(side="left", padx=(6, 0))
        self.widgets.extend((info_button, list_button))
        self._font_box(frame, 3, "font_psp", self.psp_font, self.psp_size,
                       lambda: self._choose_font(self.psp_font), lambda: self._preview("font_psp"))
        self._font_box(frame, 4, "font_dia", self.dia_font, self.dia_size,
                       lambda: self._choose_font(self.dia_font), lambda: self._preview("font_dia"),
                       self._clipped_list)
        self.patch_button = ttk.Button(frame, text="최종 패치", command=self._patch)
        self.patch_button.grid(row=5, column=0, columnspan=3, sticky="w", pady=(8, 6))
        self.widgets.append(self.patch_button)
        self.canvas = tk.Canvas(frame, height=215, background="white", highlightthickness=1, highlightbackground="#999999")
        self.canvas.grid(row=6, column=0, columnspan=3, sticky="nsew")
        ttk.Label(frame, textvariable=self.status, anchor="w").grid(row=7, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.progress = ttk.Progressbar(frame, mode="indeterminate")
        self.progress.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(6, weight=1)

    def _choose_source(self) -> None:
        initial = browse_initial_directory(self.source.get(), self.output.get())
        value = filedialog.askopenfilename(title="한글 패치 ISO 선택", initialdir=str(initial),
                                           filetypes=[("ISO", "*.iso")])
        if value:
            self.source.set(value)
            if not self.output.get().strip(): self.output.set(str(suggested_output(Path(value))))
            self._save_settings()

    def _choose_output(self) -> None:
        current = self.output.get().strip()
        initial = browse_initial_directory(current, self.source.get())
        initial_file = Path(current).name if current else ""
        value = filedialog.asksaveasfilename(title="출력 ISO 선택", initialdir=str(initial),
                                             initialfile=initial_file, defaultextension=".iso",
                                             filetypes=[("ISO", "*.iso")])
        if value:
            self.output.set(value); self._save_settings()

    def _choose_font(self, variable: tk.StringVar) -> None:
        other = self.dia_font.get() if variable is self.psp_font else self.psp_font.get()
        initial = browse_initial_directory(variable.get(), other)
        value = filedialog.askopenfilename(title="폰트 선택", initialdir=str(initial),
                                           filetypes=[("Font", "*.ttf *.ttc *.otf")])
        if value:
            variable.set(value); self._save_settings()

    def _settings_values(self) -> dict[str, str]:
        return {"source": self.source.get(), "output": self.output.get(),
                "psp_font": self.psp_font.get(), "psp_size": self.psp_size.get(),
                "dia_font": self.dia_font.get(), "dia_size": self.dia_size.get()}

    def _save_settings(self) -> None:
        try:
            save_settings(self._settings_values())
        except OSError:
            WORK_DIR.mkdir(parents=True, exist_ok=True)
            (WORK_DIR / "settings-error.log").write_text(traceback.format_exc(), encoding="utf-8")

    def _set_busy(self, value: bool, message: str) -> None:
        self.busy, state = value, "disabled" if value else "normal"
        self.status.set(message)
        for widget in self.widgets: widget.configure(state=state)
        self.progress.start(12) if value else self.progress.stop()

    def _run(self, action: str, function) -> None:
        self._set_busy(True, "처리 중...")
        def worker() -> None:
            try: self.events.put((action, function()))
            except Exception as exc:
                WORK_DIR.mkdir(parents=True, exist_ok=True)
                (WORK_DIR / "error.log").write_text(traceback.format_exc(), encoding="utf-8")
                self.events.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()
        self.root.after(100, self._poll)

    def _poll(self) -> None:
        try: action, payload = self.events.get_nowait()
        except queue.Empty:
            self.root.after(100, self._poll); return
        self._set_busy(False, "준비")
        if action.startswith("preview:"):
            image, report = payload
            kind = action.split(":", 1)[1]
            WORK_DIR.mkdir(parents=True, exist_ok=True)
            image.save(WORK_DIR / f"{kind}-preview.png")
            (WORK_DIR / f"{kind}-preview.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if kind == "font_dia":
                self.dia_inspection_cache = (tuple(report["cache_key"]), report)
            available = max(200, self.canvas.winfo_width() - 4)
            if image.width > available: image = image.resize((available, round(image.height * available / image.width)))
            self.preview_photo = ImageTk.PhotoImage(image)
            self.canvas.delete("all"); self.canvas.create_image(2, 2, anchor="nw", image=self.preview_photo)
            clipped = report.get("clipped_glyph_count", 0)
            suffix = f", 전체 잘림 {clipped}자" if kind == "font_dia" else ""
            self.status.set(f"{kind} 미리보기 완료: {report['font_size']}px, "
                            f"baseline y={report['baseline_y']}{suffix}")
        elif action == "clipped-list":
            report = payload
            self.dia_inspection_cache = (tuple(report["cache_key"]), report)
            WORK_DIR.mkdir(parents=True, exist_ok=True)
            (WORK_DIR / "font_dia-clipped-glyphs.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._show_clipped_dialog(report)
        elif action == "rom-analysis":
            self._finish_rom_analysis(payload)
        elif action == "patch":
            report = payload
            self.status.set(f"패치 완료: {report['iso']['output_iso_sha256']}")
            messagebox.showinfo("완료", f"출력 ISO를 만들었습니다.\n{report['iso']['output']}\n\nSHA-256: {report['iso']['output_iso_sha256']}")
        else:
            self.status.set(f"실패: {payload}"); messagebox.showerror("오류", str(payload))

    def _preview(self, kind: str) -> None:
        try:
            font = Path((self.psp_font if kind == "font_psp" else self.dia_font).get().strip())
            size = parse_font_size((self.psp_size if kind == "font_psp" else self.dia_size).get(), kind)
            validate_font(font, kind)
        except ValueError as exc:
            messagebox.showerror("입력 오류", str(exc)); return
        self._run(f"preview:{kind}", lambda: preview_image(kind, font, size))

    def _clipped_list(self) -> None:
        try:
            font = Path(self.dia_font.get().strip())
            size = parse_font_size(self.dia_size.get(), "font_dia")
            validate_font(font, "font_dia")
        except ValueError as exc:
            messagebox.showerror("입력 오류", str(exc)); return
        key = inspection_cache_key(font, size)
        if self.dia_inspection_cache and self.dia_inspection_cache[0] == key:
            self._show_clipped_dialog(self.dia_inspection_cache[1]); return
        self._run("clipped-list", lambda: inspect_dia_glyphs(font, size))

    def _rom_info(self) -> None:
        source = Path(self.source.get().strip())
        if not source.is_file() or source.suffix.lower() != ".iso":
            messagebox.showerror("입력 오류", "분석할 source ISO를 선택해 주세요."); return
        self._save_settings()
        self._run("rom-analysis", lambda: analyze_iso(source))

    def _finish_rom_analysis(self, analysis: dict[str, object]) -> None:
        profiles, errors = load_supported_profiles()
        existing = find_profile(profiles, str(analysis["iso_sha256"]))
        details = (f"ISO SHA-256: {analysis['iso_sha256']}\n"
                   f"ISO 크기: {analysis['iso_size']}\n"
                   f"font_psp: {analysis['resources']['font_psp']['sha256']}\n"
                   f"font_dia: {analysis['resources']['font_dia']['sha256']}")
        if existing:
            messagebox.showinfo("지원 ROM 정보", f"등록된 ROM입니다: {existing['name']}\n\n{details}")
            self.status.set(f"지원 ROM 확인: {existing['name']}"); return
        warning = (f"구조 검증을 통과한 미등록 ROM입니다.\n\n{details}\n\n"
                   "등록은 구조 호환성만 확인하며 실제 PSP 실행을 보장하지 않습니다. 등록할까요?")
        if not messagebox.askyesno("지원 ROM 등록", warning): return
        name = simpledialog.askstring("프로필 이름", "지원 ROM 표시 이름을 입력하세요.",
                                      initialvalue=str(analysis["name"]), parent=self.root)
        if not name or not name.strip(): return
        analysis["name"] = name.strip(); profiles = add_profile(profiles, analysis)
        try: save_profiles(profiles, PROFILES_PATH)
        except OSError as exc:
            messagebox.showerror("저장 오류", str(exc)); return
        self.status.set(f"지원 ROM 등록 완료: {name.strip()}")
        messagebox.showinfo("등록 완료", f"지원 ROM 프로필을 등록했습니다.\n{name.strip()}")

    def _show_profiles(self) -> None:
        profiles, errors = load_supported_profiles()
        window = tk.Toplevel(self.root); window.title("지원 ROM 목록"); window.minsize(820, 360)
        frame = ttk.Frame(window, padding=10); frame.pack(fill="both", expand=True)
        columns = ("name", "sha", "size", "kind")
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        for column, title, width in (("name", "이름", 260), ("sha", "ISO SHA-256", 390),
                                     ("size", "크기", 110), ("kind", "종류", 70)):
            tree.heading(column, text=title); tree.column(column, width=width, anchor="center")
        tree.pack(fill="both", expand=True)
        by_id = {}
        for index, profile in enumerate(profiles):
            item = tree.insert("", "end", values=(profile["name"], profile["iso_sha256"],
                profile["iso_size"], "기본" if profile.get("builtin") else "사용자"))
            by_id[item] = index
        controls = ttk.Frame(frame); controls.pack(fill="x", pady=(8, 0))
        def remove_selected() -> None:
            selection = tree.selection()
            if not selection: return
            index = by_id[selection[0]]; profile = profiles[index]
            if profile.get("builtin"):
                messagebox.showinfo("삭제 불가", "기본 RC1 프로필은 삭제할 수 없습니다.", parent=window); return
            if not messagebox.askyesno("프로필 삭제", f"{profile['name']} 프로필을 삭제할까요?", parent=window): return
            remaining = remove_profile(profiles, str(profile["iso_sha256"]))
            try: save_profiles(remaining, PROFILES_PATH)
            except OSError as exc:
                messagebox.showerror("저장 오류", str(exc), parent=window); return
            window.destroy(); self._show_profiles()
        ttk.Button(controls, text="선택 프로필 삭제", command=remove_selected).pack(side="left")
        if errors: ttk.Label(controls, text=f"무시된 프로필 오류 {len(errors)}개").pack(side="right")

    def _show_clipped_dialog(self, report: dict[str, object]) -> None:
        rows = report["clipped_glyphs"]
        if not rows:
            messagebox.showinfo("잘린 글자 목록", "현재 설정에서는 잘린 글자가 없습니다.")
            return
        window = tk.Toplevel(self.root); window.title("font_dia 잘린 글자 목록")
        window.minsize(720, 460); window.transient(self.root)
        frame = ttk.Frame(window, padding=10); frame.pack(fill="both", expand=True)
        summary = (f"{Path(str(report['font'])).name} | {report['font_size']}px | "
                   f"baseline y={report['baseline_y']} | 전체 {report['glyph_count']}자 | "
                   f"잘림 {report['clipped_glyph_count']}자")
        ttk.Label(frame, text=summary).pack(fill="x", pady=(0, 8))
        columns = ("character", "index", "slot", "unicode", "edges", "pixels", "alpha")
        tree = ttk.Treeview(frame, columns=columns, show="headings")
        headings = {"character": "글자", "index": "인덱스", "slot": "SKI 슬롯",
                    "unicode": "유니코드", "edges": "잘린 방향",
                    "pixels": "픽셀 수", "alpha": "알파 합계"}
        widths = {"character": 55, "index": 70, "slot": 80, "unicode": 90,
                  "edges": 100, "pixels": 75, "alpha": 85}
        for column in columns:
            tree.heading(column, text=headings[column]); tree.column(column, width=widths[column], anchor="center")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
        for row in rows:
            tree.insert("", "end", values=(row["character"], row["index"], row["slot"],
                row["unicode"], ", ".join(row["clipped_edges"]), row["outside_pixels"],
                row["outside_alpha_sum"]))

    def _patch(self) -> None:
        try:
            source, output = Path(self.source.get().strip()), Path(self.output.get().strip())
            psp_font, dia_font = Path(self.psp_font.get().strip()), Path(self.dia_font.get().strip())
            psp_size = parse_font_size(self.psp_size.get(), "font_psp")
            dia_size = parse_font_size(self.dia_size.get(), "font_dia")
            validate_paths(source, output, psp_font, dia_font)
            self._save_settings()
            if output.exists() and not messagebox.askyesno("덮어쓰기", f"출력 파일이 이미 있습니다.\n{output}\n\n덮어쓸까요?"): return
        except ValueError as exc:
            messagebox.showerror("입력 오류", str(exc)); return
        self._run("patch", lambda: build_output(source, output, psp_font, psp_size, dia_font, dia_size))

    def _close(self) -> None:
        if self.busy:
            messagebox.showinfo("처리 중", "현재 작업이 안전하게 끝난 뒤 창을 닫아 주세요."); return
        self._save_settings()
        self.root.destroy()


FontPspPatcherApp = Ys12FontPatcherApp


def main() -> int:
    root = tk.Tk(); Ys12FontPatcherApp(root); root.mainloop(); return 0


if __name__ == "__main__": raise SystemExit(main())
