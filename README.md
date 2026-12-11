# thor-ios26-metal-build

GitHub Actions (`macos-26`) builder for the Xiaomi 12S Ultra (`thor`, SM8475 / Adreno 730) native iOS 26.5.2 (`23F84`) userspace Metal addon:

- `NativeAdrenoMetal.bundle` (`arm64e-apple-ios26.0`, 4 KiB ad-hoc signed)
- `libvulkan_freedreno.dylib` (Mesa Turnip FD730 with Darwin KMD backend, `arm64e-apple-ios26.0`)
- `gpuaddon.bin` (`NGPUADD2` zlib archive consumed by XNU `/chosen/memory-map/GpuAddon`)
- `trust.json` (CDHashes for extra owner TrustCache module)

Pinned to `UniXNU/UniXNU@0ae5817064e64896e2bdb1b73ec5bbce6d7d68ff` (`Adreno740@fabdf173`, `AdrenoMetal@bfb49d4e`), with iOS 26.5.2 (`23F84`) deployment target (`26.0`) and disassembly-verified `23F84` `QuartzCore` addresses for `fb-bgra=1`.

The translator includes `0097-buffer-image-repack.patch` after the pinned bridge patches. It repacks Metal buffer/image copies on the GPU when Vulkan cannot express their offsets or strides directly. Registration runs before bridge cache lookup so the patch changes both the cache key and translator source identity. The artifact includes the applied patch and bridge provenance alongside the signed addon.

`0098-managed-texture-sync-repack.patch` extends repacking to Managed texture synchronization, accepts the corresponding Metal-valid layouts, and counts staging bytes. The host suite passes 29 blit tests with lavapipe and Khronos validation, including unaligned Managed synchronization and padding preservation. ASTC6x6 needs hardware validation because the host driver lacks that format.

Run 49 adds `scripts/patches/turnip-darwin-inner-shareable.patch` through `scripts/prepare-coherent-build.py`. The patch is registered at the end of `scripts/data/adreno-compiler-inputs.json`, after every existing Mesa patch. For owned BOs reported by `NativeAdrenoParamsOwnedCoherent`, Turnip defaults its CPU view to `kIOMapCopybackInnerCache`. XNU maps that as Normal write-back inner-shareable, matching the kernel SMMU leaf and keeping Vulkan's `HOST_COHERENT | HOST_CACHED` declaration aligned with the mapping contract. Setting `TU_DARWIN_COHERENT_CPU_INNER=0` selects the old `kIOMapCopybackCache` outer-shareable view for a controlled A/B run.

The registration script can validate an already fetched Mesa checkout with `--mesa-source PATH`. It applies the new patch to that checkout and calls `validate_recorded_patches`, so the recorded JSON order must reverse to the pinned source exactly. Normal workflow caching needs no manual invalidation because the cache key already hashes `scripts/data/adreno-compiler-inputs.json` and `patches/mesa/**`.

This mapping correction does not by itself prove hardware texture-cache coherence. The kernel's default coherent system-BO path has no kernel virtual alias, and its pool path is not used for default-attribute allocations. A contiguous kernel-mapped BO is zero-filled and cleaned before publication. When the client maps it CopybackInner, XNU updates tracked PV aliases and, because this kernel builds with `XNU_MONITOR=1`, the physical-aperture PTE as well. The existing CP-copy coherence probe still does not cover a pre-warmed shader texture read. Those boundaries require the static review in `run49/coherent-review/README.md` and real-device validation.
