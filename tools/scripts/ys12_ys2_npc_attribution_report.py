#!/usr/bin/env python3
"""Normalize Ys II PPSSPP dialogue traces for NPC/speaker attribution."""
from __future__ import annotations

import argparse
import base64
import csv
import json
import struct
from collections import defaultdict
from pathlib import Path


def memory_u32(hit: dict[str, object], label: str) -> int:
    memory = hit["memories"][label]
    raw = base64.b64decode(memory["base64"])
    if len(raw) < 4:
        raise ValueError(f"{label} is shorter than four bytes")
    return struct.unpack_from("<I", raw)[0]


def normalize_hits(paths: list[Path], catalogue: dict[str, object]) -> list[dict[str, object]]:
    records = catalogue["records"]
    output: list[dict[str, object]] = []
    for path in paths:
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            row = json.loads(line)
            if row.get("kind") != "dialogue_hit":
                continue
            memory = row.get("memories", {})
            operands = base64.b64decode(memory["dialogue_operands"]["base64"])
            if len(operands) < 4:
                raise ValueError(f"{path}:{line_number}: truncated dialogue operands")
            argument, text_index = struct.unpack_from("<HH", operands)
            if text_index >= len(records):
                raise ValueError(f"{path}:{line_number}: text index out of range")
            output.append({
                "source": str(path).replace("\\", "/"),
                "source_line": line_number,
                "time": row.get("time"),
                "type5_index": memory_u32(row, "type5_global"),
                "type8_index": int(row["type8Index"]),
                "type21_index": text_index,
                "condition_argument": argument,
                "handler": row.get("hit"),
                "context_pointer": f"0x{int(row['currentContextPointer']):08X}",
                "script_cursor": int(row["scriptCursor"]),
                "text": records[text_index]["text"],
            })
    return output


def build_report(hits: list[dict[str, object]]) -> dict[str, object]:
    groups: dict[tuple[int, int], list[dict[str, object]]] = defaultdict(list)
    for hit in hits:
        groups[(int(hit["type5_index"]), int(hit["type8_index"]))].append(hit)
    events = []
    for (type5, type8), rows in sorted(groups.items()):
        texts = [str(row["text"]) for row in rows]
        attribution = {"status": "unresolved", "speaker": None, "evidence": "runtime event and text relation only"}
        if any("僕はテオ" in text for text in texts):
            attribution = {"status": "confirmed", "speaker": "テオ", "evidence": "runtime self-identification: 僕はテオ"}
        if type8 == 433:
            attribution = {
                "status": "event_scene_not_single_speaker",
                "speaker": None,
                "evidence": "one persistent event context emitted sequential lines spoken by multiple scene participants",
            }
        events.append({
            "type5_index": type5,
            "type8_index": type8,
            "hit_count": len(rows),
            "type21_indices": [row["type21_index"] for row in rows],
            "texts": texts,
            "context_pointers": sorted({row["context_pointer"] for row in rows}),
            "attribution": attribution,
        })
    return {
        "hit_count": len(hits),
        "event_count": len(events),
        "confirmed_speaker_count": sum(event["attribution"]["status"] == "confirmed" for event in events),
        "important_interpretation": "opcode 0x8D first u16 is a condition input, not a speaker ID",
        "hits": hits,
        "events": events,
    }


def write_tsv(path: Path, hits: list[dict[str, object]]) -> None:
    fields = ["type5_index", "type8_index", "type21_index", "condition_argument", "context_pointer", "script_cursor", "text"]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(hits)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", type=Path, required=True)
    parser.add_argument("--trace", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tsv", type=Path, required=True)
    args = parser.parse_args()
    catalogue = json.loads(args.catalogue.read_text(encoding="utf-8"))
    report = build_report(normalize_hits(args.trace, catalogue))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_tsv(args.tsv, report["hits"])
    print(json.dumps({key: report[key] for key in ("hit_count", "event_count", "confirmed_speaker_count")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

