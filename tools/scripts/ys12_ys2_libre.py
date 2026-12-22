#!/usr/bin/env python3
"""Read, decrypt, and inspect Ys II Chronicles LIBRE.YS2."""
from __future__ import annotations
import argparse, hashlib, json, struct, sys
from pathlib import Path
MULTIPLIER = 0x3D09
class LibreError(ValueError): pass

def parse_asn_sections(data: bytes) -> list[dict[str, object]]:
    if len(data) < 0x28 or not data.startswith(b"ASN\0"): raise LibreError("missing or truncated ASN header")
    section_offsets = struct.unpack_from("<6I", data, 0x0C)
    if struct.unpack_from("<I", data, 0x24)[0] != 0xFFFFFFFF: raise LibreError("missing ASN terminator")
    sections=[]
    for index, offset in enumerate(section_offsets):
        if offset+8 > len(data): raise LibreError(f"section {index} header out of range")
        kind,count,size=struct.unpack_from("<HHI",data,offset); start=offset+8+count*4; end=start+size
        expected=section_offsets[index+1] if index+1<6 else len(data)
        if end != expected: raise LibreError(f"section {index} boundary mismatch")
        offsets=struct.unpack_from(f"<{count}I",data,offset+8) if count else ()
        if any(a>b for a,b in zip(offsets,offsets[1:])): raise LibreError(f"section {index} offsets unsorted")
        if offsets and offsets[-1]>=size: raise LibreError(f"section {index} offset out of range")
        sections.append({"index":index,"offset":offset,"offset_hex":f"0x{offset:X}","type":kind,
          "record_count":count,"data_size":size,"data_start":start,"data_start_hex":f"0x{start:X}",
          "data_end":end,"data_end_hex":f"0x{end:X}","record_offsets":offsets})
    return sections

def load_character_map(executable: bytes) -> str:
    prefix="\u3000\u304c\u3058\u305a\u305c\u305e\u3060\u3067\u3069\u203b\u203b\u3070\u30c3\u203b\u30a2\u30a4".encode("cp932")
    positions=[]; cursor=0
    while True:
        cursor=executable.find(prefix,cursor)
        if cursor<0: break
        positions.append(cursor); cursor+=1
    candidates=[]
    for position in positions:
        try: decoded=executable[position:position+512].decode("cp932")
        except UnicodeDecodeError: continue
        if len(decoded)==256 and decoded[0x0E]=="\u30a2" and decoded[0xA6]=="\u3092" and decoded[0xB1]=="\u3042" and decoded[0xDD]=="\u3093": candidates.append(decoded)
    if len(candidates)!=1: raise LibreError(f"expected one character table, found {len(candidates)}")
    return candidates[0]

def decode_ys2_text(raw: bytes, character_map: str) -> str:
    output=[]; cursor=0; controls={9:"\\t",10:"\\n",13:"\\r"}
    while cursor<len(raw) and raw[cursor]!=0:
        value=raw[cursor]
        if (0x81<=value<=0x9F or 0xE0<=value<=0xFC) and cursor+1<len(raw):
            try: output.append(raw[cursor:cursor+2].decode("cp932"))
            except UnicodeDecodeError: output.append(f"<GLYPH:{value:02X}{raw[cursor+1]:02X}>")
            cursor+=2
        elif value in controls: output.append(controls[value]); cursor+=1
        elif 0x20<=value<=0x7E: output.append(chr(value)); cursor+=1
        else:
            mapped=character_map[value]; output.append(mapped if mapped!="\u203b" else f"<BYTE:{value:02X}>"); cursor+=1
    return "".join(output)

def extract_text_records(data: bytes, character_map: str) -> list[dict[str, object]]:
    matches=[s for s in parse_asn_sections(data) if s["type"]==21]
    if len(matches)!=1: raise LibreError(f"expected one type-21 section, found {len(matches)}")
    section=matches[0]; offsets=section["record_offsets"]; start=int(section["data_start"]); size=int(section["data_size"]); records=[]
    for index,relative in enumerate(offsets):
        end=offsets[index+1] if index+1<len(offsets) else size; raw=data[start+relative:start+end]
        if len(raw)<6: raise LibreError(f"record {index} header truncated")
        declared,flags=struct.unpack_from("<HH",raw)
        # Runtime parser 0xA5DB4 starts at +4, then consumes fields in order:
        # one u16 each for 0x4000/0x8000/0x2000 and two u16 for 0x1000.
        text_start=4
        text_start += 2 if flags&0x4000 else 0
        text_start += 2 if flags&0x8000 else 0
        text_start += 2 if flags&0x2000 else 0
        text_start += 4 if flags&0x1000 else 0
        text=decode_ys2_text(raw[text_start:].split(b"\0",1)[0],character_map)
        records.append({"index":index,"offset":start+relative,"offset_hex":f"0x{start+relative:X}","record_size":len(raw),
          "declared_length":declared,"flags":flags,"flags_hex":f"0x{flags:04X}","text_start":text_start,"text":text})
    return records

def crypt_payload(data: bytes, seed: int, *, decrypt: bool) -> bytes:
    state=seed&0xFFFFFFFF; output=bytearray(len(data))
    for index,value in enumerate(data):
        state=state*MULTIPLIER&0xFFFFFFFF; key=state>>16; output[index]=(value-key if decrypt else value+key)&0xFF
    return bytes(output)

def decrypt_libre(data: bytes) -> tuple[dict[str, object],bytes]:
    if len(data)<8: raise LibreError("header shorter than 8 bytes")
    seed,size=struct.unpack_from("<II",data)
    if size!=len(data)-8: raise LibreError(f"payload size mismatch: {size} != {len(data)-8}")
    decrypted=crypt_payload(data[8:],seed,decrypt=True)
    if not decrypted.startswith(b"ASN\0"): raise LibreError("decrypted payload has no ASN magic")
    return {"seed":seed,"seed_hex":f"0x{seed:08X}","encrypted_size":size,"decrypted_size":len(decrypted),
      "decrypted_sha256":hashlib.sha256(decrypted).hexdigest().upper(),"magic":"ASN\\0"},decrypted

def main(argv=None) -> int:
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"): stream.reconfigure(encoding="utf-8",errors="backslashreplace")
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("path",type=Path); p.add_argument("--output",type=Path)
    p.add_argument("--executable",type=Path); p.add_argument("--strings-output",type=Path); p.add_argument("--overwrite",action="store_true"); p.add_argument("--json",action="store_true"); a=p.parse_args(argv)
    info,decrypted=decrypt_libre(a.path.read_bytes()); info["sections"]=[{k:v for k,v in s.items() if k!="record_offsets"} for s in parse_asn_sections(decrypted)]
    for target in (a.output,a.strings_output):
        if target and target.exists() and not a.overwrite: p.error(f"output exists: {target} (use --overwrite)")
    if a.output: a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_bytes(decrypted); info["output"]=str(a.output)
    if a.strings_output:
        if not a.executable: p.error("--strings-output requires --executable")
        records=extract_text_records(decrypted,load_character_map(a.executable.read_bytes())); a.strings_output.parent.mkdir(parents=True,exist_ok=True)
        a.strings_output.write_text(json.dumps({"record_count":len(records),"records":records},ensure_ascii=False,indent=2),encoding="utf-8"); info.update(strings_output=str(a.strings_output),text_record_count=len(records))
    print(json.dumps(info,ensure_ascii=False,indent=2) if a.json else "\n".join(f"{k}: {v}" for k,v in info.items())); return 0
if __name__=="__main__": raise SystemExit(main())
