#!/usr/bin/env python3
"""Re-encode an existing marker-8 payload without changing unpacked bytes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from tools.scripts.ys12_marker8 import decode_marker8, encode_marker8
except ModuleNotFoundError:
    from ys12_marker8 import decode_marker8, encode_marker8


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path); parser.add_argument("output", type=Path)
    parser.add_argument("--report", type=Path, required=True); parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if (args.output.exists() or args.report.exists()) and not args.overwrite:
        parser.error("output exists (use --overwrite)")
    source = args.source.read_bytes(); unpacked = decode_marker8(source).data
    encoded = encode_marker8(unpacked)
    if decode_marker8(encoded).data != unpacked:
        raise ValueError("re-encoded marker-8 round-trip mismatch")
    if len(encoded) > len(source):
        raise ValueError("re-encoded stream exceeds source allocation")
    output = encoded + bytes(len(source) - len(encoded))
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_bytes(output)
    report = {"source_size": len(source), "unpacked_size": len(unpacked),
              "encoded_size": len(encoded), "output_size": len(output),
              "unpacked_sha256": hashlib.sha256(unpacked).hexdigest().upper(),
              "output_sha256": hashlib.sha256(output).hexdigest().upper(),
              "valid": True}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
