#!/usr/bin/env python3
"""World's Worst Guard Dog: The Snack Heist — make.fun image entry.

Validates the bundled entry.png (PNG signature, IHDR dimensions,
1024x1024, at most 1 MiB) and copies it to the output directory
(/output by default, ENTRY_OUTPUT_DIR override, ./output fallback)
with mode 0644, then verifies the copy by reading it back.
Standard library only.
"""

import binascii
import hashlib
import os
import struct
import sys
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1024 * 1024  # 1 MiB


def validate_png(path: Path) -> bytes:
    data = path.read_bytes()
    if len(data) > MAX_BYTES:
        raise ValueError(f"{path} is {len(data)} bytes, over the 1 MiB limit")
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{path} does not start with the PNG signature")
    # First chunk must be IHDR: length(4) + type(4) + width(4) + height(4)
    if len(data) < 24 or data[12:16] != b"IHDR":
        raise ValueError(f"{path} is missing a valid IHDR chunk")
    width, height = struct.unpack(">II", data[16:24])
    if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        raise ValueError(
            f"{path} is {width}x{height}, expected "
            f"{EXPECTED_WIDTH}x{EXPECTED_HEIGHT}"
        )
    # IHDR chunk: 13 data bytes at offset 16, CRC-32 over type+data next.
    ihdr_crc = struct.unpack(">I", data[29:33])[0]
    if binascii.crc32(data[12:29]) & 0xFFFFFFFF != ihdr_crc:
        raise ValueError(f"{path} has a corrupt IHDR chunk (CRC mismatch)")
    if b"IEND" not in data[-16:]:
        raise ValueError(f"{path} is truncated (no IEND chunk at end)")
    return data


def output_dir() -> Path:
    override = os.environ.get("ENTRY_OUTPUT_DIR")
    if override:
        return Path(override)
    default = Path("/output")
    try:
        default.mkdir(parents=True, exist_ok=True)
        if os.access(default, os.W_OK):
            return default
    except OSError:
        pass
    return Path.cwd() / "output"


def main() -> int:
    source = Path(__file__).resolve().parent / "entry.png"
    if not source.is_file():
        print(f"error: entry image not found: {source}", file=sys.stderr)
        return 1
    try:
        data = validate_png(source)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    dest_dir = output_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "entry.png"
    # Atomic publish: write beside the target, then rename over it so a
    # reader never sees a half-written image.
    tmp = dest_dir / ".entry.png.tmp"
    tmp.write_bytes(data)
    os.chmod(tmp, 0o644)
    os.replace(tmp, dest)

    # Readback verification: the copy must be byte-identical and valid.
    copied = validate_png(dest)
    if copied != data:
        print("error: output copy differs from source", file=sys.stderr)
        return 1
    digest = hashlib.sha256(data).hexdigest()
    print(
        f"ok: {dest} ({len(data)} bytes, "
        f"{EXPECTED_WIDTH}x{EXPECTED_HEIGHT} PNG, sha256={digest})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
