#!/usr/bin/env python3
"""Manage verified source-ROM profiles for the Ys Chronicles font patcher."""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from tools.scripts.iso9660_info import SECTOR_SIZE, find_record
from tools.scripts.ys6_iso_patch import sha256_file
from tools.scripts.ys12_marker8 import decode_marker8
from tools.scripts.ys12_ski_font import parse_ski
from tools.scripts.ys12_font_psp_build import FIRST_SLOT, GLYPH_COUNT
from tools.scripts.ys12_font_psp_iso_patch import (ENTRY_SHA256 as PSP_SHA,
    ENTRY_SIZE as PSP_SIZE, INTERNAL_PATH as PSP_PATH, ISO_SHA256)
from tools.scripts.ys12_font_dia_iso_patch import (ENTRY_SHA256 as DIA_SHA,
    ENTRY_SIZE as DIA_SIZE, INTERNAL_PATH as DIA_PATH)


PROFILE_VERSION = 1
RESOURCE_NAMES = ("font_psp", "font_dia")


def _resource(path: str, size: int, digest: str) -> dict[str, object]:
    return {"internal_path": path, "logical_size": size,
            "allocated_size": math.ceil(size / SECTOR_SIZE) * SECTOR_SIZE,
            "sha256": digest.upper()}


def default_profile() -> dict[str, object]:
    return {"name": "Ys I & II Chronicles Korean RC1", "builtin": True,
            "profile_version": PROFILE_VERSION, "iso_sha256": ISO_SHA256,
            "iso_size": 1488361472,
            "resources": {"font_psp": _resource(PSP_PATH, PSP_SIZE, PSP_SHA),
                          "font_dia": _resource(DIA_PATH, DIA_SIZE, DIA_SHA)}}


def _valid_hash(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789ABCDEFabcdef" for c in value)


def normalize_profile(raw: object) -> dict[str, object] | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("name"), str) or not raw["name"].strip():
        return None
    if not _valid_hash(raw.get("iso_sha256")) or not isinstance(raw.get("iso_size"), int) or raw["iso_size"] <= 0:
        return None
    resources = raw.get("resources")
    if not isinstance(resources, dict): return None
    normalized_resources = {}
    expected_paths = {"font_psp": PSP_PATH, "font_dia": DIA_PATH}
    for name in RESOURCE_NAMES:
        item = resources.get(name)
        if not isinstance(item, dict) or not isinstance(item.get("internal_path"), str): return None
        if item["internal_path"] != expected_paths[name]: return None
        size, allocated = item.get("logical_size"), item.get("allocated_size")
        if not isinstance(size, int) or size <= 0 or not isinstance(allocated, int): return None
        if allocated < size or allocated % SECTOR_SIZE or not _valid_hash(item.get("sha256")): return None
        normalized_resources[name] = {"internal_path": item["internal_path"], "logical_size": size,
            "allocated_size": allocated, "sha256": str(item["sha256"]).upper()}
    result = {"name": raw["name"].strip(), "builtin": bool(raw.get("builtin", False)),
              "profile_version": PROFILE_VERSION, "iso_sha256": str(raw["iso_sha256"]).upper(),
              "iso_size": raw["iso_size"], "resources": normalized_resources}
    if isinstance(raw.get("registered_at"), str): result["registered_at"] = raw["registered_at"]
    return result


def load_profiles(path: Path) -> tuple[list[dict[str, object]], list[str]]:
    builtin = default_profile(); profiles = [builtin]; errors = []
    try: raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError: return profiles, errors
    except (OSError, UnicodeError, json.JSONDecodeError) as exc: return profiles, [str(exc)]
    items = raw.get("roms") if isinstance(raw, dict) else None
    if not isinstance(items, list): return profiles, ["roms 배열이 없습니다."]
    seen = {builtin["iso_sha256"]}
    for index, item in enumerate(items):
        profile = normalize_profile(item)
        if profile is None:
            errors.append(f"프로필 {index} 형식 오류"); continue
        digest = profile["iso_sha256"]
        if digest in seen: continue
        profile["builtin"] = False; seen.add(digest); profiles.append(profile)
    return profiles, errors


def save_profiles(profiles: list[dict[str, object]], path: Path) -> None:
    valid = []; seen = set()
    for raw in profiles:
        profile = normalize_profile(raw)
        if profile is None or profile["iso_sha256"] in seen: continue
        seen.add(profile["iso_sha256"]); valid.append(profile)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.stem}-", suffix=".tmp", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump({"version": PROFILE_VERSION, "roms": valid}, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally: temporary.unlink(missing_ok=True)


def find_profile(profiles: list[dict[str, object]], iso_sha256: str) -> dict[str, object] | None:
    digest = iso_sha256.upper()
    return next((profile for profile in profiles if profile["iso_sha256"] == digest), None)


def add_profile(profiles: list[dict[str, object]], raw: dict[str, object]) -> list[dict[str, object]]:
    profile = normalize_profile(raw)
    if profile is None: raise ValueError("지원 ROM 프로필 형식이 잘못됐습니다.")
    if find_profile(profiles, str(profile["iso_sha256"])): return list(profiles)
    profile["builtin"] = False
    return [*profiles, profile]


def remove_profile(profiles: list[dict[str, object]], iso_sha256: str) -> list[dict[str, object]]:
    profile = find_profile(profiles, iso_sha256)
    if profile is None: return list(profiles)
    if profile.get("builtin"): raise ValueError("기본 RC1 프로필은 삭제할 수 없습니다.")
    return [item for item in profiles if item["iso_sha256"] != profile["iso_sha256"]]


def _read_entry(iso: Path, path: str) -> tuple[bytes, object]:
    record = find_record(iso, path)
    with iso.open("rb") as stream:
        stream.seek(record.extent_lba * SECTOR_SIZE); data = stream.read(record.data_length)
    if len(data) != record.data_length: raise ValueError(f"{path}를 끝까지 읽지 못했습니다.")
    return data, record


def analyze_iso(iso: Path, name: str | None = None) -> dict[str, object]:
    if not iso.is_file(): raise ValueError("source ISO를 찾을 수 없습니다.")
    resources = {}
    for resource_name, internal_path in (("font_psp", PSP_PATH), ("font_dia", DIA_PATH)):
        data, record = _read_entry(iso, internal_path)
        decoded = decode_marker8(data).data; parsed = parse_ski(decoded)
        if len(parsed["offsets"]) < FIRST_SLOT + GLYPH_COUNT:
            raise ValueError(f"{resource_name}에 대상 한글 슬롯이 없습니다.")
        data_base = int(parsed["data_base"])
        for slot in range(FIRST_SLOT, FIRST_SLOT + GLYPH_COUNT):
            start = data_base + int(parsed["offsets"][slot])
            advance = int.from_bytes(decoded[start + 4:start + 6], "little")
            side = int.from_bytes(decoded[start + 6:start + 8], "little")
            if not 1 <= side <= 32 or not 1 <= advance <= 64:
                raise ValueError(f"{resource_name} 대상 레코드 형식이 지원 범위를 벗어납니다.")
        allocated = math.ceil(record.data_length / SECTOR_SIZE) * SECTOR_SIZE
        resources[resource_name] = {"internal_path": internal_path,
            "logical_size": record.data_length, "allocated_size": allocated,
            "sha256": hashlib.sha256(data).hexdigest().upper(), "extent_lba": record.extent_lba,
            "ski_size": len(decoded), "slot_count": len(parsed["offsets"])}
    return {"name": name or iso.stem, "builtin": False, "profile_version": PROFILE_VERSION,
            "registered_at": datetime.now(timezone.utc).isoformat(),
            "iso_sha256": sha256_file(iso), "iso_size": iso.stat().st_size, "resources": resources}
