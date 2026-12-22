#!/usr/bin/env python3
"""Convert a Ys II PPSSPP JSONL trace into verified event/dialogue relations."""
from __future__ import annotations

import argparse
import base64
import json
import struct
from pathlib import Path


def decode_u32(memory: dict[str, object]) -> int:
    raw = base64.b64decode(str(memory["base64"]))
    if len(raw) < 4:
        raise ValueError("memory response shorter than u32")
    return struct.unpack_from("<I", raw)[0]


def build_report(lines: list[dict[str, object]], text_records: dict[str, object]) -> dict[str, object]:
    starts = [line for line in lines if line.get("kind") == "trace_start"]
    hits = [line for line in lines if line.get("kind") == "breakpoint_hit"
            and line.get("hit") in ("dialogue", "conditionalDialogue")
            and "dialogue_operands" in line.get("memories", {})]
    if not starts:
        raise ValueError("trace has no start record")
    if not hits:
        raise ValueError("trace has no complete dialogue hit")
    records = text_records.get("records")
    if not isinstance(records, list):
        raise ValueError("text catalog has no records")
    relations = []
    seen = set()
    for hit in hits:
        memories = hit["memories"]
        operands = base64.b64decode(memories["dialogue_operands"]["base64"])
        if len(operands) < 4:
            raise ValueError("dialogue operands shorter than four bytes")
        argument, text_index = struct.unpack_from("<HH", operands)
        type5_index = decode_u32(memories["type5_global"])
        type8_index = int(hit["type8Index"])
        key = (type5_index, type8_index, text_index)
        if key in seen:
            continue
        seen.add(key)
        if text_index >= len(records):
            raise ValueError(f"text index out of range: {text_index}")
        relations.append({"type5_index": type5_index, "type8_index": type8_index,
                          "type21_index": text_index, "argument": argument,
                          "handler": hit["hit"], "runtime_pc": f"0x{int(hit['pc']):X}",
                          "static_pc": f"0x{int(hit['staticPc']):X}",
                          "context_pointer": f"0x{int(hit['currentContextPointer']):X}",
                          "script_pointer": f"0x{int(hit['scriptPointer']):X}",
                          "script_cursor": int(hit["scriptCursor"]),
                          "text": records[text_index]["text"]})
    return {"load_base": f"0x{int(starts[0]['loadBase']):X}",
            "complete_dialogue_hit_count": len(hits), "unique_relation_count": len(relations),
            "relations": relations}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("text_records", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    if args.output.exists() and not args.overwrite:
        parser.error(f"output exists: {args.output} (use --overwrite)")
    lines = [json.loads(line) for line in args.trace.read_text(encoding="utf-8").splitlines() if line.strip()]
    report = build_report(lines, json.loads(args.text_records.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
