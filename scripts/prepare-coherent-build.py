#!/usr/bin/env python3
"""Register the Run 49 inner-shareable Turnip mapping in pinned UniXNU."""

import argparse
import json
import subprocess
import sys
from pathlib import Path


PATCH_NAME = "turnip-darwin-inner-shareable.patch"
PATCH_RELATIVE = f"patches/mesa/{PATCH_NAME}"
MESA_COMMIT = "85fda3b36405bcaea8bffc64aa4f2651dc90770d"
OLD_OPTION = "? kIOMapCopybackCache : kIOMapWriteCombineCache"
NEW_OPTION = "? kIOMapCopybackInnerCache : kIOMapWriteCombineCache"


def git(source, *arguments, check=True):
    result = subprocess.run(
        ["git", "-C", str(source), *arguments],
        capture_output=True,
        text=True,
    )
    if check and result.returncode:
        raise RuntimeError(
            f"git {' '.join(arguments)} failed\n{result.stderr.strip()}"
        )
    return result


def load_pins(path, parser):
    try:
        pins = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        parser.error(f"Cannot read {path}: {error}")
    if pins.get("mesa", {}).get("commit") != MESA_COMMIT:
        parser.error(
            f"{path} does not pin Mesa {MESA_COMMIT}; refusing a different stack"
        )
    patches = pins.get("patches")
    if not isinstance(patches, list) or not patches:
        parser.error(f"{path} has no Mesa patch list")
    return pins


def check_patch(contents, parser):
    text = contents.decode("utf-8")
    expected = "diff --git a/src/freedreno/vulkan/tu_knl_darwin.cc b/src/freedreno/vulkan/tu_knl_darwin.cc\n"
    if text.count(expected) != 1:
        parser.error("The Run 49 patch must change tu_knl_darwin.cc exactly once")
    if text.count(f"-                      ((dw.params.flags & NativeAdrenoParamsOwnedCoherent) {OLD_OPTION});") != 1:
        parser.error("The Run 49 patch no longer replaces the expected copyback option")
    if text.count(f"+                      ((dw.params.flags & NativeAdrenoParamsOwnedCoherent) {NEW_OPTION});") != 1:
        parser.error("The Run 49 patch does not select kIOMapCopybackInnerCache")


def write_registration(unixnu, pins, contents, parser):
    patch_path = unixnu / PATCH_RELATIVE
    if not patch_path.parent.is_dir():
        parser.error(f"Missing Mesa patch directory {patch_path.parent}")
    if patch_path.exists() and patch_path.read_bytes() != contents:
        parser.error(f"Existing {patch_path} differs from the Run 49 patch")
    patch_path.write_bytes(contents)

    patches = pins["patches"]
    if PATCH_RELATIVE in patches:
        if patches[-1] != PATCH_RELATIVE:
            parser.error(f"{PATCH_RELATIVE} must remain the final Mesa patch")
    else:
        patches.append(PATCH_RELATIVE)

    inputs = unixnu / "scripts" / "data" / "adreno-compiler-inputs.json"
    inputs.write_text(json.dumps(pins, indent=2) + "\n", encoding="utf-8")
    return inputs


def validate_on_mesa(unixnu, mesa, pins, patch_path, parser):
    if git(mesa, "rev-parse", "HEAD").stdout.strip() != MESA_COMMIT:
        parser.error(f"{mesa} is not at the pinned Mesa commit")

    already_applied = not git(
        mesa, "apply", "--reverse", "--check", str(patch_path), check=False
    ).returncode
    if not already_applied:
        checked = git(mesa, "apply", "--check", str(patch_path), check=False)
        if checked.returncode:
            parser.error(
                "The Run 49 patch does not apply after the recorded Mesa stack\n"
                + checked.stderr.strip()
            )
        git(mesa, "apply", str(patch_path))

    sys.path.insert(0, str(unixnu / "scripts"))
    try:
        from mesa_patch_identity import validate_recorded_patches
    except ImportError as error:
        parser.error(f"Cannot import validate_recorded_patches: {error}")

    (unixnu / ".cache").mkdir(exist_ok=True)
    validate_recorded_patches(unixnu.resolve(), mesa.resolve(), pins)
    return already_applied


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unixnu", type=Path, help="pinned UniXNU checkout")
    parser.add_argument(
        "--mesa-source",
        type=Path,
        help=(
            "optional pinned Mesa checkout already carrying the original patch "
            "stack; the script applies the Run 49 patch there and validates the "
            "complete sequence with validate_recorded_patches"
        ),
    )
    args = parser.parse_args()

    unixnu = args.unixnu.resolve()
    source = Path(__file__).resolve().parent / "patches" / PATCH_NAME
    if not source.is_file():
        parser.error(f"Missing source patch {source}")
    contents = source.read_bytes()
    check_patch(contents, parser)

    inputs = unixnu / "scripts" / "data" / "adreno-compiler-inputs.json"
    pins = load_pins(inputs, parser)
    inputs = write_registration(unixnu, pins, contents, parser)
    patch_path = unixnu / PATCH_RELATIVE
    print(f"Registered {PATCH_RELATIVE} at the end of {inputs}")

    mesa = args.mesa_source
    if mesa is None:
        candidate = unixnu / ".cache" / "mesa-work"
        if candidate.is_dir():
            mesa = candidate
    if mesa is None:
        print("Mesa validation deferred; pass --mesa-source after fetching the pin")
        return

    already_applied = validate_on_mesa(
        unixnu, mesa.resolve(), pins, patch_path, parser
    )
    state = "already applied" if already_applied else "applied and checked"
    print(f"PASS: {PATCH_RELATIVE} is {state}; validate_recorded_patches passed")


if __name__ == "__main__":
    main()
