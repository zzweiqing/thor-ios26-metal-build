#!/usr/bin/env python3
"""Register the Run 47 blit fix in a pinned UniXNU Metal build checkout."""

import argparse
from pathlib import Path


PATCHES = ("0097-buffer-image-repack.patch", "0098-managed-texture-sync-repack.patch")
ANCHOR = "    '0096-consumer-worker-start.patch',\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unixnu", type=Path)
    args = parser.parse_args()
    source_dir = Path(__file__).resolve().parent / "patches"
    build = args.unixnu / "scripts" / "build-adreno-metal-bridge.py"
    patch_dir = args.unixnu / "drivers" / "AdrenoMetal" / "bridge" / "patches"
    if not (patch_dir / "0096-consumer-worker-start.patch").is_file():
        parser.error("The pinned AdrenoMetal submodule must be initialized")
    text = build.read_text(encoding="utf-8")
    if text.count(ANCHOR) != 1:
        parser.error("Unexpected translator patch list")
    prefix = ANCHOR
    for name in PATCHES:
        entry = f"    '{name}',\n"
        if text.count(entry) > 1 or (entry in text and prefix + entry not in text):
            parser.error(f"Unexpected placement of {name}")
        patch = patch_dir / name
        contents = (source_dir / name).read_bytes()
        if patch.exists() and patch.read_bytes() != contents:
            parser.error(f"Existing {patch} differs from the recorded patch")
        patch.write_bytes(contents)
        if entry not in text:
            text = text.replace(prefix, prefix + entry)
        prefix += entry
    build.write_text(text, encoding="utf-8")
    print(f"Registered {', '.join(PATCHES)} in {build}")


if __name__ == "__main__":
    main()
