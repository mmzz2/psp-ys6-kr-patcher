#!/usr/bin/env python3
"""Report code-proven Ys2 event-owner access paths and unresolved text edges."""
from __future__ import annotations
import argparse, csv, hashlib, json, struct
from pathlib import Path
try:
    from tools.scripts.ys12_ys2_event_context import build_context
    from tools.scripts.ys12_ys2_event_disasm import apply_psp_relocations,elf_layout
    from tools.scripts.ys12_ys2_libre import decrypt_libre,parse_asn_sections
    from tools.scripts.ys12_ys2_owner_writer import recover_owner_records
except ModuleNotFoundError:
    from ys12_ys2_event_context import build_context
    from ys12_ys2_event_disasm import apply_psp_relocations,elf_layout
    from ys12_ys2_libre import decrypt_libre,parse_asn_sections
    from ys12_ys2_owner_writer import recover_owner_records

OWNER_TABLE_VADDR=0x148548
OWNER_RECORD_SIZE=16
OWNER_EVENT_FIELD=6
OWNER_TABLE_INFERRED_COUNT=78
REPRESENTATIVE_TEXTS=(3155,5942,3580,5650)

def annotate_context(context:dict[str,object])->list[dict[str,object]]:
    return [{"text_index":edge["text_index"],"entry_index":edge["entry_index"],"command_offset":edge["command_offset"],
      "reference_kind":edge["reference_kind"],"owner_status":"unresolved_runtime_owner",
      "owner_confidence":"unresolved","owner_reason":"the table formerly treated as an owner map is an item-definition table; no NPC/map owner source has been established"}
      for edge in context["reference_edges"]]

def runtime_table_snapshot(executable:bytes)->dict[str,object]:
    records=recover_owner_records(executable);values=[{"owner_id":r["owner_id"],"event_index":r["event_index"],
      "in_type8_range":r["event_index"]<1574} for r in records]
    return {"vaddr":f"0x{OWNER_TABLE_VADDR:X}","record_size":OWNER_RECORD_SIZE,
      "event_index_field_offset":OWNER_EVENT_FIELD,"inferred_record_count":OWNER_TABLE_INFERRED_COUNT,
      "startup_decrypt":"0x10CE4","valid_decrypted_event_index_count":sum(v["in_type8_range"] for v in values),"records":values}

def weak_type5_matches(asn:bytes,entry_index:int)->list[dict[str,int]]:
    section=next(s for s in parse_asn_sections(asn) if s["type"]==5);needle=struct.pack("<H",entry_index);matches=[];offsets=section["record_offsets"]
    for record_index,relative in enumerate(offsets):
        end=offsets[record_index+1] if record_index+1<len(offsets) else section["data_size"]
        raw=asn[section["data_start"]+relative:section["data_start"]+end];position=-1
        while True:
            position=raw.find(needle,position+1)
            if position<0:break
            matches.append({"type5_record_index":record_index,"record_offset":position,"aligned_u16":position%2==0})
    return matches

def build_owner_map(executable:bytes,libre:bytes)->dict[str,object]:
    context=build_context(executable,libre);annotations=annotate_context(context);_,asn=decrypt_libre(libre)
    representative=[]
    for text_index in REPRESENTATIVE_TEXTS:
        edges=[e for e in context["reference_edges"] if e["text_index"]==text_index]
        entry_indices=sorted({e["entry_index"] for e in edges});weak=[]
        for entry_index in entry_indices:weak.extend({"entry_index":entry_index,**m} for m in weak_type5_matches(asn,entry_index))
        representative.append({"text_index":text_index,"entry_indices":entry_indices,"owner_status":"unresolved_runtime_owner",
          "weak_type5_numeric_matches":weak,"conclusion":"numeric matches are not owner proof without a code path to the runtime owner record"})
    return {"executable_sha256":hashlib.sha256(executable).hexdigest().upper(),"libre_sha256":hashlib.sha256(libre).hexdigest().upper(),
      "event_entry_count":context["event_entry_count"],"context_reference_edge_count":context["reference_edge_count"],
      "owner_relation_count":0,"unresolved_annotation_count":len(annotations),
      "owner_hypothesis_status":"rejected_item_definition_table",
      "former_owner_accessor":{"item_event_init":"0xA5A78","item_record_lookup":"0x10B4C","item_record_base_vaddr":f"0x{OWNER_TABLE_VADDR:X}",
        "record_size":16,"event_index_field_offset":6,"type8_pointer_global":"0x458BD4"},
      "confirmed_call_paths":[
        {"callsite":"0xCF5C8","item_id_source":"current selection index + 0x1E","item_event_init":"0xA5A78"},
        {"callsite":"0xCF7D8","item_id_source":"current selection index","item_event_init":"0xA5A78"}],
      "runtime_table_snapshot":runtime_table_snapshot(executable),"representative_checks":representative,
      "scope_note":"The 78-record table formerly treated as an owner table is statically encrypted item metadata. Its name pointers identify equipment and inventory items, so it does not establish NPC/map ownership for dialogue edges.",
      "owner_annotations":annotations}

def main(argv=None)->int:
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("executable",type=Path);p.add_argument("libre",type=Path)
    p.add_argument("--json-output",type=Path,required=True);p.add_argument("--tsv-output",type=Path,required=True);p.add_argument("--overwrite",action="store_true");a=p.parse_args(argv)
    for target in (a.json_output,a.tsv_output):
        if target.exists() and not a.overwrite:p.error(f"output exists: {target} (use --overwrite)")
    result=build_owner_map(a.executable.read_bytes(),a.libre.read_bytes());a.json_output.parent.mkdir(parents=True,exist_ok=True)
    a.json_output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    fields=("text_index","entry_index","command_offset","reference_kind","owner_status","owner_confidence","owner_reason")
    with a.tsv_output.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,delimiter="\t",extrasaction="ignore");writer.writeheader();writer.writerows(result["owner_annotations"])
    print(json.dumps({k:v for k,v in result.items() if k not in ("owner_annotations","runtime_table_snapshot","representative_checks")},ensure_ascii=False,indent=2));return 0
if __name__=="__main__":raise SystemExit(main())
