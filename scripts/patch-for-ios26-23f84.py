#!/usr/bin/env python3
"""Patch a pinned UniXNU@0ae581706 checkout (+ AdrenoMetal@bfb49d4e) for iOS 26.5.2 (23F84).

Changes:
1. Lower the arm64e iOS deployment target from 27.0 to 26.0 in Turnip, Rust bridge,
   and Metal plugin build scripts so iOS 26.5.2 dyld loads the binaries cleanly.
2. Replace hardcoded iPadOS 27 (24A446) QuartzCore addresses in
   drivers/AdrenoMetal/NativeAdrenoMetalPlugin.mm with disassembly-verified iOS 26.5.2 (23F84)
   QuartzCore addresses so fb-bgra=1 and EDR headroom overrides work safely without faulting.
"""
from __future__ import annotations

import sys
from pathlib import Path


def replace_exact(path: Path, old: str, new: str, expected_count: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != expected_count:
        raise SystemExit(
            f"FAIL: {path}: expected {expected_count} occurrence(s) of {old!r}, found {count}"
        )
    path.write_text(text.replace(old, new), encoding="utf-8")
    print(f"PATCHED {path.name}: {old!r} -> {new!r} ({count}x)")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: {sys.argv[0]} <UniXNU-checkout-dir>")
    root = Path(sys.argv[1]).resolve()

    # 1. Turnip: arm64e-apple-ios27.0 -> arm64e-apple-ios26.0
    replace_exact(
        root / "scripts/build-turnip-darwin.py",
        "'ios27': 'arm64e-apple-ios27.0'",
        "'ios27': 'arm64e-apple-ios26.0'",
        expected_count=1,
    )

    # 2. Metal bridge (Rust): IPHONEOS_DEPLOYMENT_TARGET='27.0' -> '26.0'
    replace_exact(
        root / "scripts/build-adreno-metal-bridge.py",
        "IPHONEOS_DEPLOYMENT_TARGET='27.0' if args.target == 'ios27' else '17.0'",
        "IPHONEOS_DEPLOYMENT_TARGET='26.0' if args.target == 'ios27' else '17.0'",
        expected_count=1,
    )

    # 3. Metal plugin bundle + Info.plist: arm64e-apple-ios27.0 / 27.0 -> 26.0
    plugin_py = root / "scripts/build-adreno-metal-plugin.py"
    replace_exact(
        plugin_py,
        "'ios27': 'arm64e-apple-ios27.0'",
        "'ios27': 'arm64e-apple-ios26.0'",
        expected_count=1,
    )
    replace_exact(
        plugin_py,
        "'MinimumOSVersion': '27.0' if IOS27 else '17.0'",
        "'MinimumOSVersion': '26.0' if IOS27 else '17.0'",
        expected_count=1,
    )

    # 4. NativeAdrenoMetalPlugin.mm: 24A446 QuartzCore VAs -> verified 23F84 (iOS 26.5.2) VAs
    # Verified from 23F84 SystemOS dyld_shared_cache_arm64e QuartzCore disassembly:
    #   _CARenderServerStart:                            0x184140ff4
    #   IOMFBDisplay::framebuffer_pixel_format:          0x183ef7874
    #     tbnz w8, #0, 0x183ef7a18 (word 0x37000608):    0x183ef7958
    #   CA_DISPLAY_EDR_HEADROOM (float, edr_headroom):   0x1ec5d109c
    #   CA_FP16_MIN_HEADROOM (float):                    0x1ec5d118c
    #   CA_FORCE_FP16_FRAMEBUFFER (uint8):               0x1ec5d124a
    #   CA_ALLOW_EDR_MIRRORING (uint8):                  0x1ec5d1264
    #   CADeviceIsVirtualized (uint8):                   0x1ec5cc3a9
    #   CADeviceIsVirtualized CFString:                  0x1ee1d8020
    mm = root / "drivers/AdrenoMetal/NativeAdrenoMetalPlugin.mm"
    old_block = """        if (void *start = dlsym(RTLD_DEFAULT, "CARenderServerStart")) {
            const uintptr_t slide = (uintptr_t)ptrauth_strip(start, ptrauth_key_function_pointer) - 0x1846dce88;
            const float one = 1.0f, never = 1e30f;
            gpu->mark(writeTask(0x1e7021014 + slide, &one, sizeof one) ? 0x6E01 : 0x6EF1);
            gpu->mark(writeTask(0x1e7021104 + slide, &never, sizeof never) ? 0x6E02 : 0x6EF2);
            const uint8_t off = 0;
            gpu->mark(writeTask(0x1e702116c + 156 + slide, &off, sizeof off) ? 0x6E03 : 0x6EF3);
            if (!strcmp(getprogname(), "backboardd") && bootArgSet("fb-bgra=1")) gpu->mark(patchFramebufferBranch(0x184461928 + slide));
            // What framebuffer_pixel_format reads in the render server, once the desktop has started (other processes draw no
            // framebuffer): 0x6E20 | 1 headroom override 1, 2 threshold above 1, 4 CA_FORCE_FP16_FRAMEBUFFER (_ca_debug_options
            // 0x1e702116c + 128), 8 CA_ALLOW_EDR_MIRRORING (+ 156), 0x10 the device-is-virtualized byte (0x1e701bdd9).
            // i35abaf83 read 0x6E23 and the framebuffer stayed RGhA (48388K swap surfaces, 8 bytes a pixel). The function has two more
            // ways to RGhA: the display's own flag (+0x6840 of the display) and, when no compression format was picked, the virtualized
            // byte, which sub_184541f10 stores once from a call with the constant CFString at 0x1e9021680; the string's text is noted
            // ("ca virtualized key ...") so the answer behind it can be found.
            static uintptr_t gSlide;
            gSlide = slide;
            pthread_t reader;
            if (!strcmp(getprogname(), "backboardd") && pthread_create(&reader, nullptr, [](void *arg) -> void * {
                sleep(30);
                const float headroom = *reinterpret_cast<volatile const float *>(0x1e7021014 + gSlide);
                const float threshold = *reinterpret_cast<volatile const float *>(0x1e7021104 + gSlide);
                const uint8_t force = *reinterpret_cast<volatile const uint8_t *>(0x1e702116c + 128 + gSlide);
                const uint8_t mirroring = *reinterpret_cast<volatile const uint8_t *>(0x1e702116c + 156 + gSlide);
                const uint8_t virtualized = *reinterpret_cast<volatile const uint8_t *>(0x1e701bdd9 + gSlide);
                static_cast<Gpu *>(arg)->mark(0x6E20 | (headroom == 1.0f ? 1 : 0) | (threshold > 1.0f ? 2 : 0) | (force ? 4 : 0) | (mirroring ? 8 : 0) |
                                              (virtualized ? 0x10 : 0));
                // A constant CFString: isa, flags, bytes, length. Only an 8-bit constant (flags 0x7c8) with a short length is read.
                const uint64_t *cf = reinterpret_cast<const uint64_t *>(0x1e9021680 + gSlide);"""

    new_block = """        if (void *start = dlsym(RTLD_DEFAULT, "CARenderServerStart")) {
            // Disassembly-verified iOS 26.5.2 (23F84) QuartzCore addresses (thor / iPhone18,2).
            const uintptr_t slide = (uintptr_t)ptrauth_strip(start, ptrauth_key_function_pointer) - 0x184140ff4;
            const float one = 1.0f, never = 1e30f;
            gpu->mark(writeTask(0x1ec5d109c + slide, &one, sizeof one) ? 0x6E01 : 0x6EF1);
            gpu->mark(writeTask(0x1ec5d118c + slide, &never, sizeof never) ? 0x6E02 : 0x6EF2);
            const uint8_t off = 0;
            gpu->mark(writeTask(0x1ec5d1264 + slide, &off, sizeof off) ? 0x6E03 : 0x6EF3);
            if (!strcmp(getprogname(), "backboardd") && bootArgSet("fb-bgra=1")) gpu->mark(patchFramebufferBranch(0x183ef7958 + slide));
            static uintptr_t gSlide;
            gSlide = slide;
            pthread_t reader;
            if (!strcmp(getprogname(), "backboardd") && pthread_create(&reader, nullptr, [](void *arg) -> void * {
                sleep(30);
                const float headroom = *reinterpret_cast<volatile const float *>(0x1ec5d109c + gSlide);
                const float threshold = *reinterpret_cast<volatile const float *>(0x1ec5d118c + gSlide);
                const uint8_t force = *reinterpret_cast<volatile const uint8_t *>(0x1ec5d124a + gSlide);
                const uint8_t mirroring = *reinterpret_cast<volatile const uint8_t *>(0x1ec5d1264 + gSlide);
                const uint8_t virtualized = *reinterpret_cast<volatile const uint8_t *>(0x1ec5cc3a9 + gSlide);
                static_cast<Gpu *>(arg)->mark(0x6E20 | (headroom == 1.0f ? 1 : 0) | (threshold > 1.0f ? 2 : 0) | (force ? 4 : 0) | (mirroring ? 8 : 0) |
                                              (virtualized ? 0x10 : 0));
                // A constant CFString: isa, flags, bytes, length. Only an 8-bit constant (flags 0x7c8) with a short length is read.
                const uint64_t *cf = reinterpret_cast<const uint64_t *>(0x1ee1d8020 + gSlide);"""

    replace_exact(mm, old_block, new_block, expected_count=1)

    # 5. scripts/rust-pac-rewrite.py: LLVM MachineOutlinerThunk outlines `[arg setup; blr xN]`
    #    into `bl _OUTLINED_FUNCTION_k` + `[arg setup; br xN]` for callee-saved GPRs x19..x28
    #    (e.g. _OUTLINED_FUNCTION_38 ending in `br x23` under ios26.0 codegen) in addition to x0..x17.
    #    x29 (FP) and x30 (LR) remain excluded and fail-closed.
    pac_py = root / "scripts/rust-pac-rewrite.py"
    old_pac = """        if 'OUTLINED_FUNCTION_' in sym_name and 0 <= tracked <= 17:
            return 'outlined_tail_call'"""
    new_pac = """        if 'OUTLINED_FUNCTION_' in sym_name and 0 <= tracked <= 28:
            if tracked > 17:
                insns_hex = [f'{read_word(data, p, vmaddr, fileoff):08x}' for p in range(sym_start, pc + 4, 4)]
                print(f'INFO: MachineOutlinerThunk {sym_name} [{sym_start:#x}..{pc + 4:#x}) words={insns_hex} -> b _nmb_pac_call_x{reg}')
            return 'outlined_tail_call'"""
    replace_exact(pac_py, old_pac, new_pac, expected_count=1)

    print("ALL 23F84 PATCHES APPLIED CLEANLY.")


if __name__ == "__main__":
    main()
