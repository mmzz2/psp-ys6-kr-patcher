#!/usr/bin/env python3
"""Build a review-oriented catalog of Ys2 LIBRE type-21 records."""
from __future__ import annotations
import argparse, csv, json, re, struct
from collections import Counter, defaultdict
from pathlib import Path
try:
    from tools.scripts.ys12_ys2_libre import decrypt_libre, extract_text_records, load_character_map, parse_asn_sections
except ModuleNotFoundError:  # Direct execution from tools/scripts.
    from ys12_ys2_libre import decrypt_libre, extract_text_records, load_character_map, parse_asn_sections

CONTROL_TAG = re.compile(r"#(?:[cCsSwWR]\d*|c)#")
SPEAKER = re.compile(r"^#c[1-6]#.+?#c#(?:\\n|$)")
DEBUG_WORDS = ("デバッグ", "テスト", "フラグ", "スタッフスクロール", "チェック用", "開発")

def classify(record: dict[str, object]) -> tuple[str, str, str]:
    text, flags = str(record["text"]), int(record["flags"])
    visible = CONTROL_TAG.sub("", text).replace("\\n", "").strip()
    if not visible: return "empty", "high", "no visible text"
    if any(word in text for word in DEBUG_WORDS): return "debug_or_development", "high", "development keyword"
    if SPEAKER.search(text): return "speaker_dialogue", "high", "speaker color-tag prefix"
    if flags == 0x2000: return "choice", "high", "flag 0x2000"
    if flags == 0x0000: return "prompt_or_control", "medium", "flag 0x0000"
    if "#R#" in text or flags == 0x4004: return "system_or_location", "medium", "system tag or flag 0x4004"
    if "\\n" in text or any(mark in text for mark in "。!?！？…"):
        return "dialogue_or_narration", "medium", "sentence punctuation or line break"
    if len(visible) <= 16: return "name_or_short_label", "low", "short standalone text"
    return "unclassified_text", "low", "no stable discriminator"

def weak_reference_statistics(data: bytes, text_count: int) -> list[dict[str, int]]:
    """Count aligned u16 values only; these are candidates, not proven references."""
    output=[]
    for section in parse_asn_sections(data):
        if section["type"] == 21: continue
        raw=data[int(section["data_start"]):int(section["data_end"])]
        values=[struct.unpack_from("<H",raw,pos)[0] for pos in range(0,len(raw)-1,2)]
        candidates=[value for value in values if value < text_count]
        output.append({"section_type":int(section["type"]),"aligned_u16_count":len(values),
          "candidate_count":len(candidates),"unique_candidate_count":len(set(candidates))})
    return output

def build_catalog(libre: bytes, executable: bytes) -> dict[str, object]:
    _,decrypted=decrypt_libre(libre); records=extract_text_records(decrypted,load_character_map(executable))
    categories=Counter(); confidences=Counter(); flags=Counter(); tags=Counter()
    for record in records:
        category,confidence,reason=classify(record); record.update(category=category,classification_confidence=confidence,classification_reason=reason)
        categories[category]+=1; confidences[confidence]+=1; flags[str(record["flags_hex"])]+=1
        tags.update(CONTROL_TAG.findall(str(record["text"])))
    return {"record_count":len(records),"classification_note":"Heuristic labels are review aids, not game-semantic proof.",
      "category_counts":dict(categories),"confidence_counts":dict(confidences),"flag_counts":dict(flags),
      "control_tag_counts":dict(tags),"weak_reference_scan":{"status":"unproven_numeric_candidates",
      "note":"Aligned u16 matches are too dense to establish references without handler semantics.",
      "sections":weak_reference_statistics(decrypted,len(records))},"records":records}

def main(argv=None) -> int:
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("libre",type=Path); p.add_argument("executable",type=Path)
    p.add_argument("--json-output",type=Path,required=True); p.add_argument("--tsv-output",type=Path,required=True); p.add_argument("--overwrite",action="store_true"); a=p.parse_args(argv)
    for target in (a.json_output,a.tsv_output):
        if target.exists() and not a.overwrite: p.error(f"output exists: {target} (use --overwrite)")
    catalog=build_catalog(a.libre.read_bytes(),a.executable.read_bytes())
    a.json_output.parent.mkdir(parents=True,exist_ok=True); a.tsv_output.parent.mkdir(parents=True,exist_ok=True)
    a.json_output.write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding="utf-8")
    fields=("index","offset_hex","record_size","declared_length","flags_hex","text_start","category","classification_confidence","classification_reason","text")
    with a.tsv_output.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,delimiter="\t",extrasaction="ignore"); writer.writeheader(); writer.writerows(catalog["records"])
    print(json.dumps({k:v for k,v in catalog.items() if k!="records"},ensure_ascii=False,indent=2)); return 0
if __name__=="__main__": raise SystemExit(main())
