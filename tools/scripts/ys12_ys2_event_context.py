#!/usr/bin/env python3
"""Build a Ys2 type-21 text catalog with proven type-8 event context."""
from __future__ import annotations
import argparse, csv, hashlib, json
from collections import Counter, defaultdict
from pathlib import Path
try:
    from tools.scripts.ys12_ys2_dialogue_catalog import build_catalog
    from tools.scripts.ys12_ys2_event_disasm import build as build_events
except ModuleNotFoundError:
    from ys12_ys2_dialogue_catalog import build_catalog
    from ys12_ys2_event_disasm import build as build_events

TEXT_KINDS={"type21_text":"direct_text","conditional_type21_text":"conditional_text"}

def command_summary(command:dict[str,object])->dict[str,object]:
    return {key:command[key] for key in ("offset","opcode_hex","kind","basic_block_id","control_flow") if key in command}

def build_context(executable:bytes,libre:bytes)->dict[str,object]:
    event=build_events(executable,libre); dialogue=build_catalog(libre,executable); texts=dialogue["records"]
    edges=[]; choice_groups=[]; invalid=[]; by_text=defaultdict(list)
    for record in event["records"]:
        commands=record["commands"]
        for position,command in enumerate(commands):
            kind=command["kind"]
            if kind in TEXT_KINDS:
                if "error" in command:
                    invalid.append({"entry_index":record["index"],"command_offset":command["offset"],"opcode_hex":command["opcode_hex"],"text_index":command.get("text_index"),"error":command["error"]})
                    continue
                text_index=command["text_index"]
                preceding=[command_summary(c) for c in commands[:position] if c.get("control_flow")=="conditional_exit"]
                edge={"reference_kind":TEXT_KINDS[kind],"entry_index":record["index"],"command_offset":command["offset"],
                  "opcode_hex":command["opcode_hex"],"basic_block_id":command["basic_block_id"],"text_index":text_index,
                  "argument":command.get("argument"),"shared_stream_entry":record["crosses_next_entry"],
                  "preceding_conditions":preceding,"previous_commands":[command_summary(c) for c in commands[max(0,position-4):position]],
                  "next_commands":[command_summary(c) for c in commands[position+1:position+4]],"evidence":"proven opcode type-21 operand",
                  "confidence":"high"}
                edges.append(edge);by_text[text_index].append(edge)
            elif kind=="u16_list" and command["opcode"]==0x8E:
                values=command["values"];selector_id=values[0] if values else None;options=[]
                for order,text_index in enumerate(values[1:]):
                    if text_index>=len(texts):
                        invalid.append({"entry_index":record["index"],"command_offset":command["offset"],"opcode_hex":"0x8E","text_index":text_index,"error":"choice index out of range"});continue
                    edge={"reference_kind":"selection_text_candidate","entry_index":record["index"],"command_offset":command["offset"],
                      "opcode_hex":"0x8E","basic_block_id":command["basic_block_id"],"text_index":text_index,"choice_order":order,
                      "shared_stream_entry":record["crosses_next_entry"],"preceding_conditions":[],
                      "previous_commands":[command_summary(c) for c in commands[max(0,position-4):position]],
                      "next_commands":[command_summary(c) for c in commands[position+1:position+4]],
                      "evidence":"0x8E passes the in-range u16 value list to a selection/UI path; exact presentation role is unresolved","confidence":"medium"}
                    edges.append(edge);by_text[text_index].append(edge);options.append(text_index)
                choice_groups.append({"entry_index":record["index"],"command_offset":command["offset"],"selector_id":selector_id,"option_text_indices":options})
    entries=[]
    for text_index in sorted(by_text):
        text=texts[text_index]; refs=by_text[text_index]; kinds=sorted({r["reference_kind"] for r in refs})
        entries.append({"text_index":text_index,"text":text["text"],"flags_hex":text["flags_hex"],"category":text["category"],
          "source_classification_confidence":text["classification_confidence"],"event_reference_kinds":kinds,"reference_count":len(refs),
          "event_context_confidence":"high","references":refs})
    kind_counts=Counter(edge["reference_kind"] for edge in edges)
    choice_category_counts=Counter(texts[e["text_index"]]["category"] for e in edges if e["reference_kind"]=="selection_text_candidate")
    return {"executable_sha256":hashlib.sha256(executable).hexdigest().upper(),"libre_sha256":hashlib.sha256(libre).hexdigest().upper(),
      "event_entry_count":event["record_count"],"text_record_count":len(texts),"context_text_count":len(entries),"reference_edge_count":len(edges),
      "reference_kind_counts":dict(kind_counts),"choice_group_count":len(choice_groups),"choice_category_counts":dict(choice_category_counts),
      "classification_note":"Event reference kinds are code-proven; speaker/scene identity remains unresolved unless separately evidenced.",
      "invalid_references":invalid,"choice_groups":choice_groups,"entries":entries,"reference_edges":edges}

def main(argv=None)->int:
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("executable",type=Path);p.add_argument("libre",type=Path)
    p.add_argument("--json-output",type=Path,required=True);p.add_argument("--tsv-output",type=Path,required=True);p.add_argument("--overwrite",action="store_true");a=p.parse_args(argv)
    for target in (a.json_output,a.tsv_output):
        if target.exists() and not a.overwrite:p.error(f"output exists: {target} (use --overwrite)")
    result=build_context(a.executable.read_bytes(),a.libre.read_bytes());a.json_output.parent.mkdir(parents=True,exist_ok=True)
    a.json_output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    texts={entry["text_index"]:entry for entry in result["entries"]};fields=("reference_kind","entry_index","command_offset","opcode_hex","basic_block_id","text_index","choice_order","argument","shared_stream_entry","category","flags_hex","confidence","text")
    with a.tsv_output.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,delimiter="\t",extrasaction="ignore");writer.writeheader()
        for edge in result["reference_edges"]:
            text=texts[edge["text_index"]];writer.writerow({**edge,"category":text["category"],"flags_hex":text["flags_hex"],"text":text["text"].replace("\t","\\t").replace("\r","\\r").replace("\n","\\n")})
    print(json.dumps({k:v for k,v in result.items() if k not in ("entries","reference_edges","choice_groups","invalid_references")},ensure_ascii=False,indent=2));return 0
if __name__=="__main__":raise SystemExit(main())
