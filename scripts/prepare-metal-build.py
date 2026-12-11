#!/usr/bin/env python3
"""Register the Run 47 blit fix in a pinned UniXNU Metal build checkout."""

import argparse
from pathlib import Path


PATCH = "0097-buffer-image-repack.patch"
ANCHOR = "    '0096-consumer-worker-start.patch',\n"
ENTRY = f"    '{PATCH}',\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unixnu", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent / "patches" / PATCH
    build = args.unixnu / "scripts" / "build-adreno-metal-bridge.py"
    patch_dir = args.unixnu / "drivers" / "AdrenoMetal" / "bridge" / "patches"
    if not (patch_dir / "0096-consumer-worker-start.patch").is_file():
        parser.error("The pinned AdrenoMetal submodule must be initialized")
    text = build.read_text(encoding="utf-8")
    if text.count(ANCHOR) != 1 or text.count(ENTRY) > 1:
        parser.error("Unexpected translator patch list")
    if ENTRY in text and ANCHOR + ENTRY not in text:
        parser.error("Unexpected placement of the translator patch")
    patch = patch_dir / PATCH
    contents = source.read_bytes()
    if patch.exists() and patch.read_bytes() != contents:
        parser.error(f"Existing {patch} differs from the Run 47 patch")
    patch.write_bytes(contents)
    if ENTRY not in text:
        build.write_text(text.replace(ANCHOR, ANCHOR + ENTRY), encoding="utf-8")
    print(f"Registered {PATCH} in {build}")


if __name__ == "__main__":
    main()
