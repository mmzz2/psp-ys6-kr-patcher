#!/usr/bin/env python3
"""Safely place the verified Korean RC1 font_psp replacement in a copied ISO."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from tools.scripts.iso9660_info import find_record
    from tools.scripts.ys6_iso_patch import (IsoPatchError, apply_patch_to_copy,
        collect_difference_ranges, range_is_allowed, sha256_file, verify_source_entry)
except ModuleNotFoundError:
    from iso9660_info import find_record
    from ys6_iso_patch import (IsoPatchError, apply_patch_to_copy,
        collect_difference_ranges, range_is_allowed, sha256_file, verify_source_entry)


ISO_SHA256 = "8C83072328CBFDB2C72172D7E47642D6C14C4B4B39783213695243F576C02942"
ENTRY_SHA256 = "F077687B62CD700BA09A7EB10D14F5034C6512E485111C8EFF75EB5925DACCC9"
INTERNAL_PATH = "PSP_GAME/USRDIR/data/etc/font_psp._sk"
ENTRY_SIZE = 966240


def patch(source: Path, replacement_path: Path, output: Path, overwrite: bool) -> dict[str, object]:
    if sha256_file(source) != ISO_SHA256:
        raise IsoPatchError("unsupported source ISO SHA-256")
    replacement = replacement_path.read_bytes()
    if len(replacement) != ENTRY_SIZE:
        raise IsoPatchError(f"replacement must preserve logical size {ENTRY_SIZE}")
    record = find_record(source, INTERNAL_PATH)
    original = verify_source_entry(source, record, ENTRY_SIZE, ENTRY_SHA256)
    apply_patch_to_copy(source, output, record, replacement, overwrite)
    patched = verify_source_entry(output, find_record(output, INTERNAL_PATH), ENTRY_SIZE,
                                  __import__("hashlib").sha256(replacement).hexdigest())
    ranges = collect_difference_ranges(source, output)
    allowed = [(record.extent_lba * 2048, record.extent_lba * 2048 + 966656)]
    outside = [item for item in ranges if not range_is_allowed(item, allowed)]
    if outside:
        raise IsoPatchError(f"changes outside font extent: {outside}")
    return {"valid": True, "source_iso_sha256": ISO_SHA256,
            "output_iso_sha256": sha256_file(output), "iso_size": output.stat().st_size,
            "internal_path": INTERNAL_PATH, "extent_lba": record.extent_lba,
            "original_sha256": __import__("hashlib").sha256(original).hexdigest().upper(),
            "replacement_sha256": __import__("hashlib").sha256(patched).hexdigest().upper(),
            "difference_range_count": len(ranges), "outside_allowed_ranges": []}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path); parser.add_argument("replacement", type=Path)
    parser.add_argument("output", type=Path); parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true"); args = parser.parse_args()
    try:
        report = patch(args.source, args.replacement, args.output, args.overwrite)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2)); return 0
    except (OSError, IsoPatchError) as exc:
        parser.exit(1, f"ISO font patch failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
