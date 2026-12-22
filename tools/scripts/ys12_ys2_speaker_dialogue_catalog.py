#!/usr/bin/env python3
"""Build a static Ys II speaker-to-dialogue translation catalog."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, deque
from io import StringIO
from pathlib import Path

try:
    from tools.scripts.ys12_ys2_event_disasm import disassemble_record, relocated_dispatch
    from tools.scripts.ys12_ys2_libre import decrypt_libre, extract_text_records, load_character_map, parse_asn_sections
    from tools.scripts.ys12_ys2_npc_object_catalog import build_catalog as build_npcs
except ModuleNotFoundError:
    from ys12_ys2_event_disasm import disassemble_record, relocated_dispatch
    from ys12_ys2_libre import decrypt_libre, extract_text_records, load_character_map, parse_asn_sections
    from ys12_ys2_npc_object_catalog import build_catalog as build_npcs

CONTROL_RE = re.compile(r"#[Ww]\d+#")


def disassemble_segments(raw: bytes, texts: list[dict[str, object]], handlers: list[int]) -> list[dict[str, object]]:
    segments = []; cursor = 0
    while cursor < len(raw):
        status, commands = disassemble_record(raw[cursor:], texts, handlers, entry_span=len(raw) - cursor)
        used = max((int(command["end_offset"]) for command in commands), default=0)
        if used <= 0:
            break
        adjusted = [{**command, "offset": int(command["offset"]) + cursor,
                     "end_offset": int(command["end_offset"]) + cursor} for command in commands]
        segments.append({"segment_offset": cursor, "status": status, "commands": adjusted})
        cursor += used
        if not commands or commands[-1].get("kind") != "end":
            break
    return segments


def build_catalog(executable: bytes, libre: bytes) -> dict[str, object]:
    npc = build_npcs(executable, libre)
    handlers, _ = relocated_dispatch(executable)
    _, asn = decrypt_libre(libre)
    sections = parse_asn_sections(asn); type8 = next(section for section in sections if section["type"] == 8)
    texts = extract_text_records(asn, load_character_map(executable)); offsets = type8["record_offsets"]

    speakers = {}
    for mapping in npc["mappings"]:
        evidence = str(mapping["evidence"])
        if mapping.get("actor_setup") == "strict_template" and evidence == "raw_opcode_candidate":
            evidence = "strict_actor_setup"
        if evidence == "raw_opcode_candidate" or not mapping.get("name"):
            continue
        key = (int(mapping["object_id"]), int(mapping["type8_index"]))
        rank = {"decoded_opcode": 1, "strict_actor_setup": 2, "runtime_confirmed": 3}[evidence]
        if key not in speakers or rank > speakers[key]["rank"]:
            speakers[key] = {"object_id": key[0], "name": mapping["name"], "root_type8": key[1],
                             "speaker_evidence": evidence, "rank": rank}

    rows = []
    for speaker in speakers.values():
        queue = deque([(int(speaker["root_type8"]), [int(speaker["root_type8"])])]); seen = set()
        while queue:
            event_index, path = queue.popleft()
            if event_index in seen or not 0 <= event_index < len(offsets): continue
            seen.add(event_index)
            start = offsets[event_index]; end = offsets[event_index + 1] if event_index + 1 < len(offsets) else type8["data_size"]
            raw = asn[type8["data_start"] + start:type8["data_start"] + end]
            for segment_number, segment in enumerate(disassemble_segments(raw, texts, handlers)):
                for command in segment["commands"]:
                    kind = command.get("kind")
                    if kind in ("spawn_type8", "call_type8"):
                        target = int(command["event_index"]); queue.append((target, path + [target]))
                    if kind not in ("type21_text", "conditional_type21_text") or "error" in command: continue
                    text_index = int(command["text_index"]); record = texts[text_index]; text = str(record["text"])
                    controls = CONTROL_RE.findall(text)
                    argument = int(command["argument"])
                    rows.append({"speaker": speaker["name"], "object_id": speaker["object_id"],
                                 "speaker_evidence": speaker["speaker_evidence"], "root_type8": speaker["root_type8"],
                                 "dialogue_type8": event_index, "type8_path": path, "segment_number": segment_number,
                                 "command_offset": command["offset"], "opcode": command["opcode_hex"],
                                 "dialogue_kind": kind, "type21_index": text_index, "text": text,
                                 "command_argument": argument,
                                 "attribution_evidence": "speaker_argument_match" if argument == speaker["object_id"] else "inherited_type8_path",
                                 "record_size": record["record_size"], "declared_length": record["declared_length"],
                                 "flags_hex": record["flags_hex"], "control_codes": controls,
                                 "has_line_break": "\\n" in text})
    rows.sort(key=lambda row: (str(row["speaker"]), int(row["root_type8"]), int(row["dialogue_type8"]),
                               int(row["segment_number"]), int(row["command_offset"])))
    return {"executable_sha256": hashlib.sha256(executable).hexdigest().upper(),
            "libre_sha256": hashlib.sha256(libre).hexdigest().upper(),
            "speaker_count": len({(row["object_id"], row["root_type8"]) for row in rows}),
            "dialogue_row_count": len(rows), "unique_type21_count": len({row["type21_index"] for row in rows}),
            "speaker_evidence_counts": dict(Counter(str(row["speaker_evidence"]) for row in rows)),
            "attribution_evidence_counts": dict(Counter(str(row["attribution_evidence"]) for row in rows)),
            "format_notes": {"record_sizes": "record_size is the current encoded record size, not spare capacity.",
                             "longer_translation": "Longer text requires rebuilding type-21 record offsets/section payload; in-place overwrite is not assumed safe.",
                             "preserve": ["#W<number>#", "#w<number>#", "line breaks", "flags and non-text record fields"]},
            "rows": rows}


def to_tsv(rows: list[dict[str, object]]) -> str:
    fields = ["speaker", "object_id", "speaker_evidence", "root_type8", "dialogue_type8", "type8_path",
              "segment_number", "command_offset", "opcode", "dialogue_kind", "command_argument", "attribution_evidence", "type21_index", "record_size",
              "declared_length", "flags_hex", "control_codes", "has_line_break", "text"]
    output = StringIO(newline=""); writer = csv.DictWriter(output, fieldnames=fields, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        rendered = dict(row); rendered["type8_path"] = ">".join(map(str, row["type8_path"])); rendered["control_codes"] = ",".join(row["control_codes"])
        rendered["text"] = str(row["text"]).replace("\\", "\\\\").replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
        writer.writerow(rendered)
    return output.getvalue()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("executable", type=Path); parser.add_argument("libre", type=Path)
    parser.add_argument("--json-output", type=Path, required=True); parser.add_argument("--tsv-output", type=Path, required=True); parser.add_argument("--overwrite", action="store_true"); args = parser.parse_args(argv)
    for path in (args.json_output, args.tsv_output):
        if path.exists() and not args.overwrite: parser.error(f"output exists: {path} (use --overwrite)")
    result = build_catalog(args.executable.read_bytes(), args.libre.read_bytes())
    args.json_output.parent.mkdir(parents=True, exist_ok=True); args.json_output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    args.tsv_output.parent.mkdir(parents=True, exist_ok=True); args.tsv_output.write_text(to_tsv(result["rows"]), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__": raise SystemExit(main())
