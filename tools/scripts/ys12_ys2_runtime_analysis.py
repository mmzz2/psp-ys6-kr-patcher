#!/usr/bin/env python3
"""Verify and report Ys2 runtime text-handler landmarks from ys2.bin."""
from __future__ import annotations
import argparse, hashlib, json, struct
from collections import Counter
from pathlib import Path

LANDMARKS={"libre_loader":0xA56E8,"libre_decrypt":0x3F82C,"asn_relocate":0xA57A8,
 "type21_parser":0xA5DB4,"decimal_parser":0x13F10,"width_parser":0x13F6C,
 "glyph_renderer":0x146DC,"progressive_text_parser":0x14C34,
 "type8_record_init":0xA5A78,"bytecode_interpreter":0xA59CC,
 "stream_read_u16_array":0xA5BAC,"event_text_command":0xA6C50}
JUMP_TABLES={"width_commands":0x12CAC4,"measure_commands":0x12CBB4,
 "render_commands":0x12CCA4,"progress_commands":0x12CD94}

def elf_load_segments(data: bytes) -> list[dict[str,int]]:
    if data[:4]!=b"\x7fELF" or data[4]!=1 or data[5]!=1: raise ValueError("expected ELF32 little-endian input")
    phoff=struct.unpack_from("<I",data,0x1C)[0]; entsize,count=struct.unpack_from("<HH",data,0x2A)
    output=[]
    for index in range(count):
        kind,offset,vaddr,_,filesz,memsz,flags,_=struct.unpack_from("<8I",data,phoff+index*entsize)
        if kind==1: output.append({"offset":offset,"vaddr":vaddr,"filesz":filesz,"memsz":memsz,"flags":flags})
    return output

def vaddr_to_offset(segments: list[dict[str,int]], address: int) -> int:
    for segment in segments:
        if segment["vaddr"]<=address<segment["vaddr"]+segment["filesz"]:
            return segment["offset"]+address-segment["vaddr"]
    raise ValueError(f"address not file-backed: 0x{address:X}")

def command_table(data: bytes,segments:list[dict[str,int]],address:int) -> dict[str,object]:
    offset=vaddr_to_offset(segments,address); values=struct.unpack_from("<60I",data,offset); default,count=Counter(values).most_common(1)[0]
    handlers={chr(0x3C+i):f"0x{value:X}" for i,value in enumerate(values) if value!=default}
    return {"address":f"0x{address:X}","file_offset":f"0x{offset:X}","default_handler":f"0x{default:X}","default_entries":count,"handlers":handlers}

def analyze(data: bytes) -> dict[str,object]:
    segments=elf_load_segments(data)
    landmarks={name:{"vaddr":f"0x{address:X}","file_offset":f"0x{vaddr_to_offset(segments,address):X}"} for name,address in LANDMARKS.items()}
    tables={name:command_table(data,segments,address) for name,address in JUMP_TABLES.items()}
    expected={"width_commands":{"<",">","C","H","K","W","c","h","k","w"},
      "measure_commands":{"<",">","C","R","S","W","c","r","s","w"},
      "render_commands":{"<",">","C","H","K","W","c","h","k","w"},
      "progress_commands":{"<",">","C","R","S","W","c","r","s","w"}}
    for name,commands in expected.items():
        if set(tables[name]["handlers"])!=commands: raise ValueError(f"unexpected {name} command table")
    return {"sha256":hashlib.sha256(data).hexdigest().upper(),"size":len(data),"load_segments":segments,
      "address_rule":"first PT_LOAD uses file_offset = vaddr + 0xC0","landmarks":landmarks,
      "asn_section_pointer_relocation_addends":[f"0x{x:X}" for x in range(0x312290,0x3122A8,4)],
      "asn_section_pointer_linked_addresses":[f"0x{x+0x146940:X}" for x in range(0x312290,0x3122A8,4)],"command_tables":tables,
      "confirmed_runtime_semantics":{"record_parser":"index -> type21 offset table; optional u16 fields for flags 0x4000, 0x8000, 0x2000 and two signed u16 fields for 0x1000",
       "declared_length":"copied to render state and decremented for glyphs and #W/#w argument",
       "C/c":"select 16-byte color/style table entry","S/s":"store low 4 bits in render state",
       "R/r":"toggle local render mode","W/w":"consume numeric display units without drawing a glyph",
       "H/h and K/k":"clear/set single-byte kana remap mode","< and >":"subtract/add numeric horizontal measure",
       "type8_to_type21":"type8 record is initialized as bytecode; handler 0xA6C50 reads two u16 values and passes the second to type21 parser"}}

def main(argv=None)->int:
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("executable",type=Path);p.add_argument("--json-output",type=Path);p.add_argument("--overwrite",action="store_true");a=p.parse_args(argv)
    result=analyze(a.executable.read_bytes()); text=json.dumps(result,ensure_ascii=False,indent=2)
    if a.json_output:
        if a.json_output.exists() and not a.overwrite:p.error(f"output exists: {a.json_output} (use --overwrite)")
        a.json_output.parent.mkdir(parents=True,exist_ok=True);a.json_output.write_text(text,encoding="utf-8")
    print(text);return 0
if __name__=="__main__":raise SystemExit(main())
