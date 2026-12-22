#!/usr/bin/env python3
"""Conservatively disassemble Ys2 type-8 event records and link type-21 text."""
from __future__ import annotations
import argparse, hashlib, json, struct
from pathlib import Path
try:
    from tools.scripts.ys12_ys2_libre import decrypt_libre,load_character_map,extract_text_records,parse_asn_sections,decode_ys2_text
except ModuleNotFoundError:
    from ys12_ys2_libre import decrypt_libre,load_character_map,extract_text_records,parse_asn_sections,decode_ys2_text

SHT_PSP_REL=0x700000A0

def elf_layout(data:bytes):
    phoff=struct.unpack_from("<I",data,0x1C)[0]; phentsize,phnum=struct.unpack_from("<HH",data,0x2A)
    segments=[]
    for i in range(phnum):
        kind,offset,vaddr,_,filesz,memsz,flags,_=struct.unpack_from("<8I",data,phoff+i*phentsize)
        if kind==1:segments.append({"offset":offset,"vaddr":vaddr,"filesz":filesz,"memsz":memsz,"flags":flags})
    shoff=struct.unpack_from("<I",data,0x20)[0];shentsize,shnum=struct.unpack_from("<HH",data,0x2E)
    relocs=[]
    for i in range(shnum):
        fields=struct.unpack_from("<10I",data,shoff+i*shentsize)
        if fields[1]==SHT_PSP_REL:relocs.append({"offset":fields[4],"size":fields[5],"entry_size":fields[9]})
    return segments,relocs

def apply_psp_relocations(data:bytes)->tuple[bytearray,dict[str,int]]:
    segments,sections=elf_layout(data);image=bytearray(data);pending={};counts={2:0,4:0,5:0,6:0}
    for section in sections:
        for pos in range(section["offset"],section["offset"]+section["size"],section["entry_size"]):
            relative,info=struct.unpack_from("<II",data,pos);kind=info&0xFF;source=(info>>8)&0xFF;target=(info>>16)&0xFF
            if source>=len(segments) or target>=len(segments):raise ValueError("relocation segment index out of range")
            where=segments[source]["offset"]+relative;base=segments[target]["vaddr"]
            word=struct.unpack_from("<I",image,where)[0];counts[kind]=counts.get(kind,0)+1;key=(source,target)
            if kind==2:struct.pack_into("<I",image,where,(word+base)&0xFFFFFFFF)
            elif kind==4:struct.pack_into("<I",image,where,(word&0xFC000000)|(((word&0x03FFFFFF)+(base>>2))&0x03FFFFFF))
            elif kind==5:pending.setdefault(key,[]).append((where,word))
            elif kind==6:
                lo=word&0xFFFF;lo=lo-0x10000 if lo&0x8000 else lo
                his=pending.pop(key,[])
                for hi_where,hi_word in his:
                    value=((hi_word&0xFFFF)<<16)+lo+base
                    struct.pack_into("<I",image,hi_where,(hi_word&0xFFFF0000)|(((value+0x8000)>>16)&0xFFFF))
                struct.pack_into("<I",image,where,(word&0xFFFF0000)|((lo+base)&0xFFFF))
            else:raise ValueError(f"unsupported relocation type {kind}")
    if any(pending.values()):raise ValueError("unpaired HI16 relocation")
    names={2:"R_MIPS_32",4:"R_MIPS_26",5:"R_MIPS_HI16",6:"R_MIPS_LO16"}
    return image,{names.get(k,f"R_MIPS_{k}"):v for k,v in sorted(counts.items())}

def relocated_dispatch(executable:bytes)->tuple[list[int],dict[str,object]]:
    image,counts=apply_psp_relocations(executable);segments,_=elf_layout(executable)
    # Relocated HI16/LO16 at 0xA59D8/0xA59E0 forms the table vaddr.
    hi=struct.unpack_from("<I",image,segments[0]["offset"]+0xA59D8)[0]&0xFFFF
    lo=struct.unpack_from("<I",image,segments[0]["offset"]+0xA59E0)[0]&0xFFFF;lo=lo-0x10000 if lo&0x8000 else lo
    address=(hi<<16)+lo
    segment=next(s for s in segments if s["vaddr"]<=address<s["vaddr"]+s["filesz"])
    offset=segment["offset"]+address-segment["vaddr"]
    handlers=list(struct.unpack_from("<220I",image,offset))
    return handlers,{"vaddr":f"0x{address:X}","file_offset":f"0x{offset:X}","relocation_counts":counts}

# Sizes are proven from handler stream-position updates for commands needed by
# the current conservative traversal. Unknown commands stop only that record.
FIXED_OPERANDS={
  0x00:0,0x01:0,0x02:0,0x03:0,0x04:0,0x05:0,0x06:0,0x07:0,
  0x08:0,0x09:0,0x0A:2,0x0B:9,0x0C:1,0x0D:0,0x0E:0,0x0F:4,0x10:0,
  0x12:4,0x14:0,0x15:2,0x16:0,0x17:2,0x18:2,0x1A:0,0x1C:0,0x1D:2,0x1E:0,0x1F:0,
  0x20:4,0x21:2,0x22:6,0x23:2,0x26:10,0x2C:6,0x30:6,0x32:6,0x34:2,0x37:0,
  0x38:3,0x39:3,0x3A:1,0x3D:1,0x3E:2,0x40:0,0x41:0,0x4C:3,0x4D:3,
  0x50:6,0x52:4,0x53:10,0x56:0,0x58:16,0x5A:16,0x67:2,0x68:6,0x69:4,0x6D:3,0x70:4,0x72:6,0x7B:4,0x80:10,0x81:12,0x83:2,0x87:4,0x88:4,
  0x8C:4,0x8D:4,0x8F:3,0x90:2,0x91:2,0x92:2,0x93:2,
  0x84:4,0x94:4,0x95:4,0x96:0,0x97:6,0x98:5,0x99:5,0x9A:3,
  0x9F:2,0xA0:3,0xA3:3,0xA4:6,0xA6:4,0xAA:12,0xB0:3,0xB1:3,0xB7:1,
}
NUL_STRING_OPCODES={0x51}
COUNTED_U16_OPCODES={0x11,0x13,0x60,0x6F,0x8E}
CONDITIONAL_EXIT_OPCODES={0x10,0x11,0x13,0x15,0x16,0x18,0x1A}

def disassemble_record(raw:bytes,text_records:list[dict[str,object]],handlers:list[int],entry_span:int|None=None):
    if entry_span is None:entry_span=len(raw)
    commands=[];cursor=0;status="complete"
    while cursor<len(raw):
        start=cursor;opcode=raw[cursor];cursor+=1
        item={"offset":start,"opcode":opcode,"opcode_hex":f"0x{opcode:02X}","handler":f"0x{handlers[opcode]:X}" if opcode<len(handlers) else None}
        if opcode==0x01:
            item.update(kind="end",end_offset=cursor,control_flow="exit",successors=["record_exit"]);commands.append(item)
            if cursor<entry_span and status=="complete":status="trailing_data"
            break
        if opcode in NUL_STRING_OPCODES:
            end=raw.find(b"\0",cursor)
            if end<0:item.update(kind="inline_text",end_offset=len(raw),error="missing NUL");commands.append(item);status="truncated";break
            item.update(kind="inline_text",raw_hex=raw[cursor:end].hex(),text=raw[cursor:end].decode("cp932",errors="backslashreplace"));cursor=end+1;item["end_offset"]=cursor;commands.append(item);continue
        if opcode in COUNTED_U16_OPCODES:
            if cursor>=len(raw):item.update(kind="truncated",end_offset=len(raw));commands.append(item);status="truncated";break
            count=raw[cursor];size=1+count*2
            if cursor+size>len(raw):item.update(kind="truncated",end_offset=len(raw));commands.append(item);status="truncated";break
            values=list(struct.unpack_from(f"<{count}H",raw,cursor+1));item.update(kind="u16_list",count=count,values=values);cursor+=size;item["end_offset"]=cursor
            if opcode in CONDITIONAL_EXIT_OPCODES:item.update(control_flow="conditional_exit",successors=[cursor,"record_exit"])
            commands.append(item);continue
        size=FIXED_OPERANDS.get(opcode)
        if size is None:
            item.update(kind="unknown",end_offset=cursor,remaining_size=len(raw)-cursor,remaining_hex=raw[cursor:cursor+64].hex());commands.append(item);status="unknown_opcode";break
        if cursor+size>len(raw):item.update(kind="truncated",end_offset=len(raw));commands.append(item);status="truncated";break
        operands=raw[cursor:cursor+size];cursor+=size;item.update(kind="command",end_offset=cursor,operands_hex=operands.hex())
        if opcode in CONDITIONAL_EXIT_OPCODES:item.update(control_flow="conditional_exit",successors=[cursor,"record_exit"])
        if opcode in (0x0A,0x1D):
            event_index=struct.unpack("<H",operands)[0]
            item.update(kind="spawn_type8" if opcode==0x0A else "call_type8",event_index=event_index)
        elif opcode==0x80:
            object_id,*values=struct.unpack("<5H",operands)
            item.update(kind="configure_actor_transform",object_id=object_id,values=values)
        elif opcode==0x83:
            object_id=struct.unpack("<H",operands)[0]
            item.update(kind="activate_actor",object_id=object_id)
        elif opcode==0x84:
            object_id,event_index=struct.unpack("<HH",operands)
            item.update(kind="assign_object_type8",object_id=object_id,event_index=event_index)
        elif opcode==0xA6:
            object_id,value=struct.unpack("<2H",operands)
            item.update(kind="configure_actor_c4",object_id=object_id,value=value)
        elif opcode==0xAA:
            object_id,*values=struct.unpack("<6H",operands)
            item.update(kind="configure_actor_110",object_id=object_id,values=values)
        elif opcode==0x8C:
            argument,text_index=struct.unpack("<HH",operands);item.update(kind="type21_text",argument=argument,text_index=text_index)
            if text_index<len(text_records):item["text"]=text_records[text_index]["text"]
            else:item["error"]="text index out of range";status="invalid_reference"
        elif opcode==0x8D:
            argument,text_index=struct.unpack("<HH",operands);item.update(kind="conditional_type21_text",argument=argument,text_index=text_index)
            if text_index<len(text_records):item["text"]=text_records[text_index]["text"]
            else:item["error"]="text index out of range";status="invalid_reference"
        commands.append(item)
    else:
        if status=="complete":status="missing_end"
    block=0
    for item in commands:
        item.update(basic_block_id=block,reachable=True)
        if item.get("control_flow") in ("conditional_exit","exit"):block+=1
    return status,commands

def build(executable:bytes,libre:bytes):
    handlers,dispatch=relocated_dispatch(executable)
    if handlers[0x8C]!=0xA6C50:raise ValueError(f"opcode 0x8C handler mismatch: 0x{handlers[0x8C]:X}")
    _,asn=decrypt_libre(libre);sections=parse_asn_sections(asn);type8=next(s for s in sections if s["type"]==8)
    texts=extract_text_records(asn,load_character_map(executable));offsets=type8["record_offsets"];records=[];reverse={}
    for index,relative in enumerate(offsets):
        next_relative=offsets[index+1] if index+1<len(offsets) else type8["data_size"]
        entry_span=next_relative-relative;analysis_end=min(type8["data_size"],relative+0x10000)
        raw=asn[type8["data_start"]+relative:type8["data_start"]+analysis_end]
        status,commands=disassemble_record(raw,texts,handlers,entry_span)
        for command in commands:
            if command["kind"] in ("type21_text","conditional_type21_text") and "error" not in command:
                reverse.setdefault(str(command["text_index"]),[]).append(index)
        analysis_bytes=max((c["end_offset"] for c in commands),default=0)
        records.append({"index":index,"offset_hex":f"0x{type8['data_start']+relative:X}","entry_span":entry_span,"analysis_bytes":analysis_bytes,"crosses_next_entry":analysis_bytes>entry_span,"status":status,"commands":commands})
    from collections import Counter
    return {"executable_sha256":hashlib.sha256(executable).hexdigest().upper(),"dispatch":dispatch,"opcode_count":len(handlers),
      "text_opcode":{"opcode":"0x8C","handler":"0xA6C50","operand_layout":"u16 argument, u16 type21_index"},
      "scope_note":"Conservative pass uses proven fixed/variable lengths; unknown or state-dependent opcodes stop only the current entry traversal.",
      "control_flow_note":"Opcodes 0x10, 0x11, 0x13, 0x15, 0x16, 0x18, and 0x1A may conditionally replace the runtime cursor with the record-exit cursor; both fall-through and record_exit are retained statically.",
      "opcode_evidence":{
        "0x10":{"handler":"0xA9F38","layout":"no operands","flow":"conditional record exit"},
        "0x0A":{"handler":"0xA6ECC","layout":"u16 type8 index","flow":"create persistent event context"},
        "0x1D":{"handler":"0xA6F1C","layout":"u16 type8 index","flow":"execute nested event immediately"},
        "0x53":{"handler":"0xA6AA4","helper":"0xA5BAC","layout":"5 u16 values (10 bytes)"},
        "0x58":{"handler":"0xA67DC","helper":"0xA5BAC","layout":"8 u16 values (16 bytes)"},
        "0x68":{"handler":"0xA6978","helper":"0xA5BAC","layout":"3 u16 values (6 bytes)"},
        "0x81":{"handler":"0xABFB4","helper":"0xA5BAC","layout":"6 u16 values (12 bytes)"},
        "0x84":{"handler":"0xAAF0C","helper":"0xA5BAC","layout":"u16 object ID, u16 type8 index","effect":"store type8 index at actor +0x21E (interaction subrecord +0x02)"},
        "0x80":{"handler":"0xAC64C","layout":"5 u16 values","effect":"resolve/create actor and configure transform-like values"},
        "0x83":{"handler":"0xA7298","layout":"u16 object ID","effect":"resolve object ID and activate/update actor"},
        "0xA6":{"handler":"0xA9BDC","layout":"u16 object ID, u16 value","effect":"store value at actor +0xC4 and set actor +0x108"},
        "0xAA":{"handler":"0xAC114","layout":"u16 object ID, 5 u16 values","effect":"store five values across actor +0x110..+0x120"},
        "0x11":{"handler":"0xAC434","helper":"0xAC2C4","layout":"u8 count followed by count u16 IDs","flow":"conditional record exit"},
        "0x13":{"handler":"0xAC960","helper":"0xAC79C","layout":"u8 count followed by count u16 IDs","flow":"conditional record exit"},
        "0x0D":{"handler":"0xA9524","layout":"no operands"},"0x1F":{"handler":"0xA95A8","layout":"no operands"},
        "0x2C":{"handler":"0xAF168","layout":"6 bytes"},"0x52":{"handler":"0xA77A4","layout":"4 bytes"},
        "0x97":{"handler":"0xAB948","layout":"6 bytes"},"0xA0":{"handler":"0xA812C","layout":"3 bytes"},
        "0x32":{"handler":"0xAF378","layout":"u16 slot followed by u32 value"},
        "0x3E":{"handler":"0xA8664","layout":"signed u16"},
        "0x18":{"handler":"0xAA0C0","layout":"u16 object ID","flow":"conditional record exit"},
        "0x70":{"handler":"0xAFB24","helper":"0xAF60C","layout":"signed fixed-point u32"},
        "0x21":{"handler":"0xA98F8","layout":"u16 slot"},
        "0x60":{"handler":"0xA90CC","layout":"u8 count followed by count u16 values"},
        "0x16":{"handler":"0xAA148","layout":"no operands","flow":"conditional record exit"},
        "0x1A":{"handler":"0xAB2E0","layout":"no operands","flow":"conditional record exit"},
        "0x1E":{"handler":"0xA9560","layout":"no operands"},
        "0x7B":{"handler":"0xB0088","layout":"u32 value"},
        "0x23":{"handler":"0xA98B8","layout":"u16 slot"},
        "0x15":{"handler":"0xA9F9C","layout":"u16 map/state ID","flow":"conditional record exit"},
        "0x5A":{"handler":"0xAC524","helper":"0xA5BAC","layout":"8 u16 values (16 bytes)"},
        "0xA4":{"handler":"0xAF68C","helper":"0xAF60C","layout":"u16 object ID followed by signed fixed-point u32"},
        "0xB7":{"handler":"0xA8BA8","layout":"u8 register slot"},
        "0x26":{"handler":"0xAECD4","helper":"0xAEB5C","layout":"u16 slot followed by two u32 bounds"},
        "0x30":{"handler":"0xAF220","layout":"u16 slot followed by u32 mask"},
        "0x50":{"handler":"0xA797C","layout":"6 signed byte components"},
        "0x72":{"handler":"0xA92E4","layout":"6 bytes"}},
      "supported_opcodes":[f"0x{x:02X}" for x in sorted(set(FIXED_OPERANDS)|NUL_STRING_OPCODES|COUNTED_U16_OPCODES)],
      "record_count":len(records),"status_counts":dict(Counter(r["status"] for r in records)),"reverse_type21_references":reverse,"records":records}

def main(argv=None)->int:
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("executable",type=Path);p.add_argument("libre",type=Path);p.add_argument("--json-output",type=Path,required=True);p.add_argument("--overwrite",action="store_true");a=p.parse_args(argv)
    if a.json_output.exists() and not a.overwrite:p.error(f"output exists: {a.json_output} (use --overwrite)")
    result=build(a.executable.read_bytes(),a.libre.read_bytes());a.json_output.parent.mkdir(parents=True,exist_ok=True);a.json_output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="records" and k!="reverse_type21_references"},ensure_ascii=False,indent=2));return 0
if __name__=="__main__":raise SystemExit(main())
