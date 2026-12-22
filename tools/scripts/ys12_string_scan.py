#!/usr/bin/env python3
"""Read-only CP932 string candidate scanner for Ys I & II Chronicles files."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def configure_utf8_output() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="backslashreplace")


def is_sjis_lead(value: int) -> bool:
    return 0x81 <= value <= 0x9F or 0xE0 <= value <= 0xFC


def is_sjis_trail(value: int) -> bool:
    return 0x40 <= value <= 0x7E or 0x80 <= value <= 0xFC


def is_japanese(text: str) -> bool:
    return any(
        "\u3040" <= char <= "\u30ff"
        or "\u3400" <= char <= "\u9fff"
        or char in "、。！？ー『』「」・…"
        for char in text
    )


def scan_cp932(data: bytes, min_chars: int = 4) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    index = 0
    while index < len(data):
        start = index
        cursor = index
        japanese_units = 0
        while cursor < len(data):
            value = data[cursor]
            if value in (0x09, 0x0A, 0x0D) or 0x20 <= value <= 0x7E or 0xA1 <= value <= 0xDF:
                cursor += 1
                continue
            if is_sjis_lead(value) and cursor + 1 < len(data) and is_sjis_trail(data[cursor + 1]):
                japanese_units += 1
                cursor += 2
                continue
            break
        if japanese_units and cursor > start:
            raw = data[start:cursor]
            try:
                text = raw.decode("cp932")
            except UnicodeDecodeError:
                text = ""
            if len(text) >= min_chars and is_japanese(text):
                results.append(
                    {
                        "offset": start,
                        "offset_hex": f"0x{start:X}",
                        "byte_length": len(raw),
                        "text": text.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t"),
                        "terminated_by_nul": cursor < len(data) and data[cursor] == 0,
                    }
                )
            index = max(cursor + 1, start + 1)
        else:
            index += 1
    return results


def main(argv: list[str] | None = None) -> int:
    configure_utf8_output()
    parser = argparse.ArgumentParser(description="YS1&2 Chronicles CP932 문자열 후보 검색기")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-chars", type=int, default=4)
    parser.add_argument("--limit", type=int, default=0, help="파일별 출력 상한(0은 전체)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    payload = []
    for path in args.paths:
        candidates = scan_cp932(path.read_bytes(), args.min_chars)
        shown = candidates[: args.limit or None]
        payload.append({"path": str(path), "candidate_count": len(candidates), "candidates": shown})

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for item in payload:
            print(f"{item['path']}: {item['candidate_count']} candidates")
            for candidate in item["candidates"]:
                print(f"  {candidate['offset_hex']} ({candidate['byte_length']}): {candidate['text']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
