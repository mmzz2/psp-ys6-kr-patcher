#!/usr/bin/env python3
"""Build a normalized NPC object to type-8 activation report from PPSSPP trace."""
from __future__ import annotations

import argparse
import base64
import csv
import json
import struct
from collections import defaultdict
from pathlib import Path


def decode_object_record(hit: dict[str, object]) -> dict[str, int | str]:
    pointer = int(hit["registers"]["s2"])
    memory = hit["memories"].get("reg_s2")
    if not memory or int(memory["address"]) != pointer:
        raise ValueError("missing s2 object memory")
    raw = base64.b64decode(memory["base64"])
    if len(raw) < 6:
        raise ValueError("s2 object record is truncated")
    object_id, event_index, flags = struct.unpack_from("<HHH", raw)
    return {
        "object_pointer": f"0x{pointer:08X}",
        "object_id": object_id,
        "type8_index": event_index,
        "flags": flags,
    }


def normalize_trace(path: Path, load_base: int) -> list[dict[str, object]]:
    output = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        hit = json.loads(line)
        if hit.get("kind") != "activation_hit":
            continue
        record = decode_object_record(hit)
        argument_index = int(hit["type8Index"])
        if record["type8_index"] != argument_index:
            raise ValueError(f"{path}:{line_number}: s2 +2 does not match a0")
        raw_type5 = base64.b64decode(hit["memories"]["type5_global"]["base64"])
        if len(raw_type5) < 4:
            raise ValueError(f"{path}:{line_number}: type5 global is truncated")
        output.append({
            "source_line": line_number,
            "time": hit.get("time"),
            "point": hit["point"],
            "runtime_pc": f"0x{int(hit['pc']):08X}",
            "static_pc": f"0x{int(hit['pc']) - load_base:X}",
            "runtime_ra": f"0x{int(hit['registers']['ra']):08X}",
            "static_ra": f"0x{int(hit['registers']['ra']) - load_base:X}",
            "type5_index": struct.unpack_from("<I", raw_type5)[0],
            **record,
        })
    return output


def build_report(hits: list[dict[str, object]], previous: dict[str, object] | None = None) -> dict[str, object]:
    names: dict[int, str] = {}
    if previous:
        for event in previous.get("events", []):
            attribution = event.get("attribution", {})
            if attribution.get("status") == "confirmed" and attribution.get("speaker"):
                names[int(event["type8_index"])] = str(attribution["speaker"])
    groups: dict[tuple[int, int], list[dict[str, object]]] = defaultdict(list)
    for hit in hits:
        groups[(int(hit["object_id"]), int(hit["type8_index"]))].append(hit)
    mappings = []
    for (object_id, event_index), rows in sorted(groups.items()):
        pointers = sorted({str(row["object_pointer"]) for row in rows})
        mappings.append({
            "object_id": object_id,
            "type8_index": event_index,
            "speaker": names.get(event_index),
            "hit_count": len(rows),
            "object_pointers": pointers,
            "pointer_stable": len(pointers) == 1,
            "flags": sorted({int(row["flags"]) for row in rows}),
            "confidence": "object_confirmed",
            "evidence": "0x77944 loads u16 at s2+2 into a0 immediately before calling 0xA633C; runtime s2+0/+2 match object/event",
        })
    return {
        "hit_count": len(hits),
        "mapping_count": len(mappings),
        "static_activation_callsite": "0x77948",
        "static_event_load": "0x77944: lhu a0, 0x02(s2)",
        "object_layout": {"object_id": "+0x00 u16", "type8_index": "+0x02 u16", "flags": "+0x04 u16"},
        "hits": hits,
        "mappings": mappings,
    }


def write_tsv(path: Path, mappings: list[dict[str, object]]) -> None:
    fields = ["object_id", "type8_index", "speaker", "hit_count", "object_pointers", "pointer_stable", "flags", "confidence"]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        for row in mappings:
            writer.writerow({**row, "object_pointers": ",".join(row["object_pointers"]), "flags": ",".join(map(str, row["flags"]))})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--previous-attribution", type=Path)
    parser.add_argument("--load-base", type=lambda value: int(value, 0), default=0x08804000)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tsv", type=Path, required=True)
    args = parser.parse_args()
    previous = json.loads(args.previous_attribution.read_text(encoding="utf-8")) if args.previous_attribution else None
    report = build_report(normalize_trace(args.trace, args.load_base), previous)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_tsv(args.tsv, report["mappings"])
    print(json.dumps({key: report[key] for key in ("hit_count", "mapping_count")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

