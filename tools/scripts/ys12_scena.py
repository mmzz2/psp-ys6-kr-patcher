#!/usr/bin/env python3
"""Read-only Ys I SCENA.DAT parser for Ys I & II Chronicles."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path


class ScenaError(ValueError):
    pass


def configure_utf8_output() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="backslashreplace")


def parse_scena(data: bytes) -> list[dict[str, object]]:
    if len(data) < 8:
        raise ScenaError("헤더가 잘렸습니다")
    line_count, text_size = struct.unpack_from("<II", data, 0)
    table_end = 8 + line_count * 4
    if table_end > len(data):
        raise ScenaError("길이 테이블이 파일 범위를 벗어납니다")
    lengths = struct.unpack_from(f"<{line_count}i", data, 8)
    if any(length < -1 for length in lengths):
        raise ScenaError("-1 이외의 음수 길이가 있습니다")
    expected_size = sum(length for length in lengths if length >= 0)
    if expected_size != text_size or table_end + text_size != len(data):
        raise ScenaError("헤더의 텍스트 크기와 실제 파일 경계가 일치하지 않습니다")

    decoded = bytes(value ^ 0xA5 for value in data[table_end:])
    entries: list[dict[str, object]] = []
    cursor = 0
    for index, length in enumerate(lengths):
        if length == -1:
            entries.append({"index": index, "length": -1, "text_offset": None, "text": None})
            continue
        raw = decoded[cursor : cursor + length]
        text_bytes = raw[:-1] if raw.endswith(b"\0") else raw
        try:
            text = text_bytes.decode("cp932")
        except UnicodeDecodeError as exc:
            raise ScenaError(f"항목 {index}를 CP932로 디코딩할 수 없습니다: {exc}") from exc
        entries.append(
            {
                "index": index,
                "length": length,
                "text_offset": table_end + cursor,
                "text_offset_hex": f"0x{table_end + cursor:X}",
                "nul_terminated": raw.endswith(b"\0"),
                "text": text,
            }
        )
        cursor += length
    return entries


def main(argv: list[str] | None = None) -> int:
    configure_utf8_output()
    parser = argparse.ArgumentParser(description="YS1 SCENA.DAT 읽기 전용 추출기")
    parser.add_argument("path", type=Path)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--from-index", type=int, default=0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    entries = parse_scena(args.path.read_bytes())
    selected = [entry for entry in entries if entry["index"] >= args.from_index]
    if args.limit:
        selected = selected[: args.limit]
    if args.json:
        print(json.dumps({"path": str(args.path), "entry_count": len(entries), "entries": selected}, ensure_ascii=False, indent=2))
    else:
        print(f"{args.path}: {len(entries)} entries")
        for entry in selected:
            text = "<unused>" if entry["text"] is None else str(entry["text"]).replace("\n", "\\n")
            print(f"[{entry['index']:04d}] {entry.get('text_offset_hex', '-')} len={entry['length']}: {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
