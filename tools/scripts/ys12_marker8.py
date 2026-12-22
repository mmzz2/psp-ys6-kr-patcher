#!/usr/bin/env python3
"""Decode the Falcom BZ/marker-8 streams used by Ys I & II Chronicles PSP.

The token grammar is independently validated against the Japanese PSP data.
The initial grammar reference was uyjulian's MIT-licensed
falcom_psp_iso_unpack.py (CEgPacks2::UnpackBZMode2).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from dataclasses import dataclass
from pathlib import Path


class Marker8Error(ValueError):
    pass


@dataclass
class DecodeResult:
    data: bytes
    consumed: int
    tokens: int
    blocks: int = 1


class _FlagWriter:
    def __init__(self) -> None:
        self.data = bytearray(b"\0\0")
        self.flag_offset = 0
        self.flag_capacity = 8
        self.flag_count = 0
        self.flag_value = 0

    def flag(self, value: int) -> None:
        if self.flag_count == self.flag_capacity:
            self._flush()
            self.flag_offset = len(self.data)
            self.data.extend(b"\0\0")
            self.flag_capacity = 16
            self.flag_count = 0
            self.flag_value = 0
        if value:
            self.flag_value |= 1 << self.flag_count
        self.flag_count += 1

    def byte(self, value: int) -> None:
        self.data.append(value & 0xFF)

    def _flush(self) -> None:
        value = self.flag_value << 8 if self.flag_capacity == 8 else self.flag_value
        struct.pack_into("<H", self.data, self.flag_offset, value)

    def finish(self) -> bytes:
        self._flush()
        return bytes(self.data)


def _emit_length(writer: _FlagWriter, length: int) -> None:
    if not 2 <= length <= 269:
        raise Marker8Error(f"unsupported match length {length}")
    if length <= 5:
        for _ in range(length - 2):
            writer.flag(0)
        writer.flag(1)
    elif length <= 13:
        writer.flag(0); writer.flag(0); writer.flag(0); writer.flag(0); writer.flag(1)
        value = length - 6
        for shift in (2, 1, 0):
            writer.flag((value >> shift) & 1)
    else:
        for _ in range(5):
            writer.flag(0)
        writer.byte(length - 14)


def encode_bz(data: bytes) -> bytes:
    """Encode one independent BZ block with deterministic greedy LZ matching."""
    writer = _FlagWriter()
    chains: dict[bytes, list[int]] = {}
    position = 0
    while position < len(data):
        best_length = best_distance = 0
        if position + 2 <= len(data):
            key = data[position:position + 2]
            candidates = chains.get(key, [])
            for previous in reversed(candidates[-96:]):
                distance = position - previous
                if distance > 0x1FFF:
                    continue
                limit = min(269, len(data) - position)
                length = 2
                while length < limit and data[previous + length] == data[position + length]:
                    length += 1
                if length > best_length:
                    best_length, best_distance = length, distance
                    if length == limit:
                        break
        if best_length >= 2:
            high, low = best_distance >> 8, best_distance & 0xFF
            if best_distance <= 0xFF:
                writer.flag(1); writer.flag(0)
                writer.byte(best_distance)
            else:
                writer.flag(1); writer.flag(1)
                for shift in (4, 3, 2, 1, 0):
                    writer.flag((high >> shift) & 1)
                writer.byte(low)
            _emit_length(writer, best_length)
            consumed = best_length
        else:
            writer.flag(0); writer.byte(data[position])
            consumed = 1
        for offset in range(consumed):
            current = position + offset
            if current + 2 <= len(data):
                key = data[current:current + 2]
                bucket = chains.setdefault(key, [])
                bucket.append(current)
                while bucket and current - bucket[0] > 0x1FFF:
                    bucket.pop(0)
        position += consumed
    writer.flag(1); writer.flag(1)
    for _ in range(5):
        writer.flag(0)
    writer.byte(0)
    return writer.finish()


def encode_marker8(data: bytes, block_output_size: int = 0xF000) -> bytes:
    if block_output_size <= 0:
        raise Marker8Error("block output size must be positive")
    output = bytearray(struct.pack("<II", 8, len(data)))
    for start in range(0, len(data), block_output_size):
        encoded = encode_bz(data[start:start + block_output_size])
        block_size = len(encoded) + 2
        if block_size > 0xFFFF:
            raise Marker8Error(f"encoded block exceeds u16 size: {block_size}")
        output.extend(struct.pack("<H", block_size))
        output.extend(encoded)
        if start + block_output_size < len(data):
            output.append(1)
    return bytes(output)


def decode_bz(data: bytes, expected_size: int | None = None) -> DecodeResult:
    if len(data) < 2:
        raise Marker8Error("stream is shorter than initial flags")
    source = 2
    flags = int.from_bytes(data[:2], "little") >> 8
    bits = 8
    output = bytearray()
    tokens = 0

    def getflag() -> int:
        nonlocal source, flags, bits
        if bits == 0:
            if source + 2 > len(data):
                raise Marker8Error("truncated flag word")
            flags = int.from_bytes(data[source:source + 2], "little")
            source += 2
            bits = 16
        flag = flags & 1
        flags >>= 1
        bits -= 1
        return flag

    def byte() -> int:
        nonlocal source
        if source >= len(data):
            raise Marker8Error("truncated token payload")
        value = data[source]
        source += 1
        return value

    def copy_back(distance: int) -> None:
        if distance <= 0 or distance > len(output):
            raise Marker8Error(f"invalid back-reference distance {distance} at output {len(output)}")
        run = 2
        if getflag() == 0:
            run += 1
            if getflag() == 0:
                run += 1
                if getflag() == 0:
                    run += 1
                    if getflag() == 0:
                        if getflag() == 0:
                            run = byte() + 0xE
                        else:
                            run = 0
                            for _ in range(3):
                                run = (run << 1) | getflag()
                            run += 6
        for _ in range(run):
            output.append(output[-distance])

    while True:
        tokens += 1
        if getflag() == 0:
            output.append(byte())
        elif getflag() == 0:
            copy_back(byte())
        else:
            high = 0
            for _ in range(5):
                high = (high << 1) | getflag()
            low = byte()
            if high != 0:
                copy_back(low | (high << 8))
            elif low > 2:
                copy_back(low)
            elif low == 0:
                break
            else:
                long_run = getflag()
                run = 0
                for _ in range(4):
                    run = (run << 1) | getflag()
                if long_run:
                    run = (run << 8) | byte()
                run += 0xE
                output.extend(bytes([byte()]) * run)
        if expected_size is not None and len(output) > expected_size:
            raise Marker8Error(f"output exceeds declared size {expected_size}")
    if expected_size is not None and len(output) != expected_size:
        raise Marker8Error(f"decoded size {len(output)} != declared size {expected_size}")
    return DecodeResult(bytes(output), source, tokens)


def decode_marker8(data: bytes) -> DecodeResult:
    if len(data) < 8:
        raise Marker8Error("marker-8 wrapper is shorter than 8 bytes")
    marker, expected_size = struct.unpack_from("<II", data)
    if marker != 8:
        raise Marker8Error(f"unexpected marker {marker}")
    source = 8
    output = bytearray()
    tokens = 0
    blocks = 0
    while len(output) < expected_size:
        if source + 2 > len(data):
            raise Marker8Error("truncated block header")
        block_size = int.from_bytes(data[source:source + 2], "little")
        if block_size < 4 or source + block_size > len(data):
            raise Marker8Error(f"invalid block size {block_size} at {source}")
        block = data[source + 2:source + block_size]
        result = decode_bz(block)
        if result.consumed != len(block):
            raise Marker8Error(
                f"block at {source} consumed {result.consumed} of {len(block)} bytes"
            )
        output.extend(result.data)
        tokens += result.tokens
        blocks += 1
        source += block_size
        if len(output) > expected_size:
            raise Marker8Error(f"output exceeds declared size {expected_size}")
        if len(output) < expected_size:
            if source >= len(data):
                raise Marker8Error("missing block continuation byte")
            continuation = data[source]
            source += 1
            if continuation == 0:
                raise Marker8Error("stream ended before declared output size")
    if len(output) != expected_size:
        raise Marker8Error(f"decoded size {len(output)} != declared size {expected_size}")
    return DecodeResult(bytes(output), source, tokens, blocks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    for path in (args.output, args.json_output):
        if path and path.exists() and not args.overwrite:
            parser.error(f"output exists: {path} (use --overwrite)")
    raw = args.input.read_bytes()
    result = decode_marker8(raw)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(result.data)
    report = {"input": str(args.input), "input_size": len(raw),
              "input_sha256": hashlib.sha256(raw).hexdigest().upper(),
              "output": str(args.output), "output_size": len(result.data),
              "output_sha256": hashlib.sha256(result.data).hexdigest().upper(),
              "consumed": result.consumed, "trailing_bytes": len(raw) - result.consumed,
              "tokens": result.tokens, "blocks": result.blocks}
    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
