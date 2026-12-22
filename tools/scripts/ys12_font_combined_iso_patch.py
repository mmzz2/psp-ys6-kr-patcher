#!/usr/bin/env python3
"""Apply verified font_psp and font_dia files to one copied Korean RC1 ISO."""
from __future__ import annotations

import hashlib
import math
import shutil
from pathlib import Path

from tools.scripts.iso9660_info import SECTOR_SIZE, find_record
from tools.scripts.ys6_iso_patch import (
    IsoPatchError,
    collect_difference_ranges,
    range_is_allowed,
    sha256_file,
    verify_source_entry,
)
from tools.scripts.ys12_font_psp_iso_patch import (
    ENTRY_SHA256 as PSP_ENTRY_SHA256,
    ENTRY_SIZE as PSP_ENTRY_SIZE,
    INTERNAL_PATH as PSP_INTERNAL_PATH,
    ISO_SHA256,
)
from tools.scripts.ys12_font_dia_iso_patch import (
    ENTRY_SHA256 as DIA_ENTRY_SHA256,
    ENTRY_SIZE as DIA_ENTRY_SIZE,
    INTERNAL_PATH as DIA_INTERNAL_PATH,
)
from tools.scripts.ys12_supported_rom_profiles import default_profile, normalize_profile


RESOURCES = {
    "font_psp": (PSP_INTERNAL_PATH, PSP_ENTRY_SIZE, PSP_ENTRY_SHA256),
    "font_dia": (DIA_INTERNAL_PATH, DIA_ENTRY_SIZE, DIA_ENTRY_SHA256),
}


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def patch_both(source: Path, font_psp: bytes, font_dia: bytes, output: Path,
               overwrite: bool = False, profile: dict[str, object] | None = None) -> dict[str, object]:
    if source.resolve() == output.resolve():
        raise IsoPatchError("입력 ISO와 출력 ISO 경로가 같습니다.")
    selected = normalize_profile(profile or default_profile())
    if selected is None: raise IsoPatchError("지원 ROM 프로필 형식이 잘못됐습니다.")
    actual_iso_hash = sha256_file(source)
    if actual_iso_hash != selected["iso_sha256"] or source.stat().st_size != selected["iso_size"]:
        raise IsoPatchError("source ISO가 선택된 지원 ROM 프로필과 다릅니다.")
    replacements = {"font_psp": font_psp, "font_dia": font_dia}
    records = {}
    originals = {}
    for name in replacements:
        resource = selected["resources"][name]
        internal_path = str(resource["internal_path"]); size = int(resource["logical_size"])
        expected_hash = str(resource["sha256"])
        replacement = replacements[name]
        if len(replacement) != size:
            raise IsoPatchError(f"{name} 크기는 {size}바이트여야 합니다.")
        record = find_record(source, internal_path)
        allocated = math.ceil(record.data_length / SECTOR_SIZE) * SECTOR_SIZE
        if allocated != int(resource["allocated_size"]):
            raise IsoPatchError(f"{name} 할당 크기가 프로필과 다릅니다.")
        records[name] = record
        originals[name] = verify_source_entry(source, record, size, expected_hash)
    if output.exists() and not overwrite:
        raise IsoPatchError(f"출력 ISO가 이미 존재합니다: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, output)
    try:
        with output.open("r+b") as handle:
            for name, replacement in replacements.items():
                record = records[name]
                allocated = math.ceil(record.data_length / SECTOR_SIZE) * SECTOR_SIZE
                handle.seek(record.extent_lba * SECTOR_SIZE)
                handle.write(replacement)
                handle.write(bytes(allocated - len(replacement)))
            handle.flush()
        allowed = []
        details = {}
        for name, replacement in replacements.items():
            resource = selected["resources"][name]
            internal_path = str(resource["internal_path"]); size = int(resource["logical_size"])
            record = find_record(output, internal_path)
            actual = verify_source_entry(output, record, size, _digest(replacement))
            allocated = math.ceil(size / SECTOR_SIZE) * SECTOR_SIZE
            start = record.extent_lba * SECTOR_SIZE
            allowed.append((start, start + allocated))
            details[name] = {
                "internal_path": internal_path,
                "extent_lba": record.extent_lba,
                "logical_size": size,
                "allocated_size": allocated,
                "original_sha256": _digest(originals[name]),
                "replacement_sha256": _digest(actual),
            }
        ranges = collect_difference_ranges(source, output)
        outside = [item for item in ranges if not range_is_allowed(item, allowed)]
        if outside:
            raise IsoPatchError(f"허용된 폰트 extent 밖에서 변경이 발견됐습니다: {outside}")
        return {
            "valid": True,
            "source_iso_sha256": actual_iso_hash,
            "profile_name": selected["name"],
            "output_iso_sha256": sha256_file(output),
            "iso_size": output.stat().st_size,
            "resources": details,
            "difference_range_count": len(ranges),
            "outside_allowed_ranges": [],
        }
    except Exception:
        output.unlink(missing_ok=True)
        raise
