#!/usr/bin/env python3
"""Entry program for make.fun news-image-20261129.

The repository holds the finished front page as entry.png (JPEG bytes under
that name, which the rules allow: the gate tells PNG from JPEG by the first
bytes). This program copies it to /output/entry.png, unchanged, so both
grader runs write identical bytes.

Run it locally with:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py

Before copying, it checks the three gate limits itself (whole file, at most
1 MiB, at most 1024 by 1024 pixels) and prints any failure on stderr instead
of copying a file the gate would refuse. Only the Python standard library
is used, and the program never touches the network.
"""

import os
import shutil
import struct
import sys
import zlib
from pathlib import Path

BYTE_CAP = 1_048_576
PIXEL_CAP = 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def dimensions(data: bytes):
    """(width, height) of a PNG or JPEG, or None when the bytes say neither."""
    if data[:8] == PNG_MAGIC and len(data) >= 24 and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])
    if data[:3] == b"\xff\xd8\xff":
        pos = 2
        while pos + 9 <= len(data) and data[pos] == 0xFF:
            marker = data[pos + 1]
            if marker == 0xFF:
                pos += 1
            elif marker in (0x01,) or 0xD0 <= marker <= 0xD9:
                pos += 2
            elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
                return width, height
            else:
                pos += 2 + struct.unpack(">H", data[pos + 2:pos + 4])[0]
    return None


def whole_file(data: bytes):
    """Why `data` is not a whole image file, or None when it is complete."""
    if data[:8] == PNG_MAGIC:
        pos = 8
        while pos + 12 <= len(data):
            length, kind = struct.unpack(">I4s", data[pos:pos + 8])
            end = pos + 12 + length
            if end > len(data):
                return f"PNG ends inside its {kind.decode('latin-1')} chunk"
            stored = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])[0]
            actual = zlib.crc32(data[pos + 4:pos + 8 + length]) & 0xFFFFFFFF
            if stored != actual:
                return f"PNG chunk {kind.decode('latin-1')} fails its checksum"
            if kind == b"IEND":
                if end != len(data):
                    return "trailing bytes after the PNG IEND chunk"
                return None
            pos = end
        return "PNG has no IEND chunk"
    if data[:3] == b"\xff\xd8\xff":
        if data[-2:] != b"\xff\xd9":
            return "JPEG has no end-of-image marker"
        # A JPEG must also carry at least one scan: without an SOS marker
        # the file is a header with no picture in it.
        if b"\xff\xda" not in data:
            return "JPEG has no scan (SOS marker)"
        return None
    return "not a PNG or JPEG (unrecognised first bytes)"


def main() -> int:
    here = Path(__file__).resolve().parent
    source = here / "entry.png"
    data = source.read_bytes()
    problems = []
    fault = whole_file(data)
    if fault is not None:
        problems.append(fault)
    if len(data) > BYTE_CAP:
        problems.append(f"{len(data):,} bytes exceeds the {BYTE_CAP:,} byte cap")
    size = dimensions(data)
    if size is None:
        problems.append("image dimensions cannot be read")
    elif size[0] > PIXEL_CAP or size[1] > PIXEL_CAP:
        problems.append(f"{size[0]}x{size[1]} pixels exceeds {PIXEL_CAP}x{PIXEL_CAP}")
    if problems:
        print(f"entry.png refused ({'; '.join(problems)})", file=sys.stderr)
        return 1
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, out_dir / "entry.png")
    print(f"copied entry.png ({len(data):,} bytes, {size[0]}x{size[1]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
