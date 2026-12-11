# thor-ios26-metal-build

GitHub Actions (`macos-26`) builder for the Xiaomi 12S Ultra (`thor`, SM8475 / Adreno 730) native iOS 26.5.2 (`23F84`) userspace Metal addon:

- `NativeAdrenoMetal.bundle` (`arm64e-apple-ios26.0`, 4 KiB ad-hoc signed)
- `libvulkan_freedreno.dylib` (Mesa Turnip FD730 with Darwin KMD backend, `arm64e-apple-ios26.0`)
- `gpuaddon.bin` (`NGPUADD2` zlib archive consumed by XNU `/chosen/memory-map/GpuAddon`)
- `trust.json` (CDHashes for extra owner TrustCache module)

Pinned to `UniXNU/UniXNU@0ae5817064e64896e2bdb1b73ec5bbce6d7d68ff` (`Adreno740@fabdf173`, `AdrenoMetal@bfb49d4e`), with iOS 26.5.2 (`23F84`) deployment target (`26.0`) and disassembly-verified `23F84` `QuartzCore` addresses for `fb-bgra=1`.
