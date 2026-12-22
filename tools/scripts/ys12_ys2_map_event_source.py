#!/usr/bin/env python3
"""Trace Ys II type-5 scenario scripts into persistent type-8 event contexts."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

try:
    from tools.scripts.ys12_ys2_event_disasm import build, disassemble_record, relocated_dispatch
    from tools.scripts.ys12_ys2_libre import decrypt_libre, parse_asn_sections
except ModuleNotFoundError:
    from ys12_ys2_event_disasm import build, disassemble_record, relocated_dispatch
    from ys12_ys2_libre import decrypt_libre, parse_asn_sections


def event_links(commands: list[dict[str, object]], limit: int) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    valid, invalid = [], []
    for command in commands:
        if command.get("kind") not in ("spawn_type8", "call_type8"):
            continue
        link = {"command_offset": command["offset"], "kind": command["kind"],
                "event_index": command["event_index"]}
        (valid if int(command["event_index"]) < limit else invalid).append(link)
    return valid, invalid


def build_analysis(executable: bytes, libre: bytes) -> dict[str, object]:
    type8_analysis = build(executable, libre)
    handlers, dispatch = relocated_dispatch(executable)
    _, asn = decrypt_libre(libre)
    sections = parse_asn_sections(asn)
    type5 = next(s for s in sections if s["type"] == 5)
    offsets = type5["record_offsets"]
    type5_records, type5_edges, invalid_edges = [], [], []
    status_counts: Counter[str] = Counter()
    for index, relative in enumerate(offsets):
        end = offsets[index + 1] if index + 1 < len(offsets) else type5["data_size"]
        status, commands = disassemble_record(asn[type5["data_start"] + relative:type5["data_start"] + end], [], handlers)
        valid, invalid = event_links(commands, int(type8_analysis["record_count"]))
        for link in valid:
            type5_edges.append({"type5_index": index, **link})
        for link in invalid:
            invalid_edges.append({"type5_index": index, **link})
        status_counts[status] += 1
        type5_records.append({"index": index, "status": status, "record_size": end - relative,
                              "type8_link_count": len(valid), "type8_links": valid})

    graph: dict[int, set[int]] = defaultdict(set)
    texts: dict[int, set[int]] = defaultdict(set)
    for record in type8_analysis["records"]:
        valid, _ = event_links(record["commands"], int(type8_analysis["record_count"]))
        graph[int(record["index"])].update(int(x["event_index"]) for x in valid)
        texts[int(record["index"])].update(int(x["text_index"]) for x in record["commands"]
                                            if x.get("kind") in ("type21_text", "conditional_type21_text") and "error" not in x)

    graph_edge_count = sum(len(v) for v in graph.values())
    graph_source_count = sum(bool(targets) for targets in graph.values())
    root_summaries = []
    for type5_index in sorted({int(x["type5_index"]) for x in type5_edges}):
        roots = {int(x["event_index"]) for x in type5_edges if int(x["type5_index"]) == type5_index}
        seen, reachable_texts, stack = set(), set(), list(roots)
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            reachable_texts.update(texts[current])
            stack.extend(graph[current] - seen)
        root_summaries.append({"type5_index": type5_index, "root_type8_indices": sorted(roots),
                               "reachable_type8_count": len(seen),
                               "reachable_type21_indices": sorted(reachable_texts)})

    return {
        "executable_sha256": hashlib.sha256(executable).hexdigest().upper(),
        "libre_sha256": hashlib.sha256(libre).hexdigest().upper(),
        "dispatch": dispatch,
        "confirmed_consumers": [
            {"function": "0xA5A78", "role": "item-table event initializer", "index_source": "item record +0x06"},
            {"function": "0xA628C", "role": "persistent type-8 context allocator", "index_source": "a0"},
            {"function": "0xA6F1C", "role": "immediate nested type-8 executor", "index_source": "opcode 0x1D u16"},
        ],
        "scenario_root": {"function": "0xA61C8", "type5_pointer_global": "0x458BD0",
                          "type5_index_global": "0x2754FC", "callers": ["0x384D8", "0x3878C"]},
        "persistent_context": {"allocator": "0xA628C", "node_size": 40, "payload_offset": 8,
                               "payload_size": 32, "type8_index_offset": 0, "script_pointer_offset": 4,
                               "list_sentinel": "0x458BB4", "current_context_global": "0x458BBC",
                               "bulk_restore": "0xA6380", "serialized_header_count_offset": 8,
                               "serialized_records_offset": 12, "serialized_record_stride": 32,
                               "restore_callsite": "0x23DCC"},
        "type5": {"record_count": len(offsets), "status_counts": dict(status_counts),
                  "valid_direct_type8_edge_count": len(type5_edges),
                  "invalid_direct_type8_edge_count": len(invalid_edges),
                  "direct_type8_unique_count": len({int(x["event_index"]) for x in type5_edges}),
                  "records": type5_records, "direct_edges": type5_edges, "invalid_edges": invalid_edges},
        "type8_graph": {"edge_count": graph_edge_count, "source_count": graph_source_count,
                        "root_summaries": root_summaries,
                        "root_with_reachable_dialogue_count": sum(bool(x["reachable_type21_indices"]) for x in root_summaries)},
        "conclusion": "Static code proves scenario-script and persistent-context sources, but no recovered type-5 root reaches a currently decoded dialogue command; NPC/map ownership is not statically established.",
        "dynamic_observation_spec": {
            "breakpoints": [
                {"address": "0xA628C", "capture": "a0 type8 index; caller ra"},
                {"address": "0xA6380", "capture": "a0 serialized context block; count at +8; 32-byte records at +12"},
                {"address": "0xA6C50", "capture": "current context pointer at 0x458BBC; type8 index at context +0; text operands in bytecode"},
            ],
            "map_context": "capture type5 index at 0x2754FC at each 0xA61C8 call",
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("libre", type=Path)
    parser.add_argument("--json-output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    if args.json_output.exists() and not args.overwrite:
        parser.error(f"output exists: {args.json_output} (use --overwrite)")
    result = build_analysis(args.executable.read_bytes(), args.libre.read_bytes())
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {k: v for k, v in result.items() if k not in ("type5", "type8_graph")}
    summary["type5_summary"] = {k: v for k, v in result["type5"].items() if k not in ("records", "direct_edges", "invalid_edges")}
    summary["type8_graph_summary"] = {k: v for k, v in result["type8_graph"].items() if k != "root_summaries"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
