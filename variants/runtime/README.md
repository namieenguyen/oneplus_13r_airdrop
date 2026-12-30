# OnePlus 13R runtime experiment v0.3.1

**Private experiment for CPH2645 / OP5D3BL1 on OxygenOS 16.0.10.500(EX01).** A temporary ADB test started discovery and restored stock. The full ZIP and WebUI have not been tested on hardware. No Apple peer or transfer was verified. Loading the helper runs kernel code. A failure may cause loss of Wi-Fi, a kernel crash or a forced restart. Keep an independent recovery route.

## Discovery and cleanup

Mosey needs approximate location for the Android Wi-Fi country-code callback. The controller checks the owner grant before switching Wi-Fi. It does not grant location. The USB test left precise and background location off. Close Quick Share after any transfer before disabling the session. The module checks sender and receiver status, stops its services, verifies the Wonder PHY and only then closes a leftover monitor interface. It refuses live unload on a radio fault or uncertain teardown.

While installed and enabled, KernelSU applies the added Mosey SELinux rules at boot. They allow opening and configuring a TUN device and creating a private TUN socket. Three operations on Mosey's own UDP sockets can change interface flags, MTU and hardware address. Android cannot restrict those operations to the Wonder interface by name. SELinux remains enforcing. Removing the module and rebooting drops those rules.

On a fragmented phone mac80211 can fail to allocate 128 KiB during Wonder registration. The test controller rolled back to stock in that case. The installed controls do not compact memory or drop caches. The successful lab test used memory compaction before Wonder registration.

## Scope

This is a separate KernelSU build with the same module ID as v0.2.4. Boot still enables the existing Mosey app filter and userspace support. It leaves stock radio startup alone. No boot hook loads the cache helper, driver or firmware. Action retains the two-press flow. WebUI enable starts a session directly after permission and identity checks. Disable attempts to restore the original pair. Close Quick Share first. A radio fault or uncertain transition locks live controls until reboot. Remove before an OTA.

The [S23 Ultra release](https://github.com/dtechterminal/s23-ultra-tweaks/blob/v1.8.22/device/tweaks.sh#L724-L754) and its [memory helper](https://github.com/dtechterminal/s23-ultra-tweaks/blob/c08e38526512ef07d2a64e9b3aa48965f4d94cd6/src/mhifix/mhifix.c) informed the design. The S23 script uses temporary firmware mounts, a helper to free MHI tables and DDR, and a PCIe bandwidth workaround. Its fallback removes mounts and loads the stock driver. It does not establish a verified reverse cache transition on this device.

## Differences for the 13R

- The helper uses the OnePlus headers, the exported MHI controller lookup for PCI 0000:01:00.0 and CNSS memory queries. It checks the controller, device, driver and firmware identities. It takes the device, CNSS driver-ops and MHI PM locks without waiting. The controller is assumed to remain registered. Concurrent CNSS, PCI, MHI or external Wi-Fi management is unsupported.
- With 512 KiB MHI segments both images use 13 data entries, or 12 if the 512 KiB SBL is skipped. MHI rewrites all their vectors. The helper checks the actual table geometry and refuses any other layout. It leaves MHI and crash dump buffers intact.
- Mode 0 checks active stock firmware. Mode 2 checks active Samsung firmware. They verify the full QMI ID, the cached PHY CRC, the DDR and calibration layout, and report the DDR size. Only modes 1 and 3 release DDR and PHY, respectively on the way out of stock and Samsung. Both require the same measured DDR size, host driver absent, PCI link down, CNSS off and MHI disabled. CNSS allocates replacements at the next startup. The 0x810000 calibration size and two-segment layout are conservative assumptions from the reference. Any difference blocks the swap. The donor's future QMI requests cannot be established from the files alone.
- The control script verifies SHA-256 and stages only amss20.bin and phy_ucode20.elf in RAM. It requires init and ueventd to share its mount namespace. It binds the files individually, read-only, under /vendor/firmware_mnt/image/kiwi. Both OnePlus regulatory databases, board file and calibration allocation stay in place. The 13R advertises Gen3, so this build leaves its PCIe callback unchanged.
- The host and Wonder modules are the local 139P and 1.6.5 builds. The firmware pair is from the S24 Ultra EZJB set distributed with the S23 port. The lab run verified c3-01013 and its cached PHY. Long-term stability remains unknown. If insertion or an identity check fails after startup begins, reboot instead of forcing another reload.

## Validation order

The packaged `validate.sh` has two explicit lab operations. Neither runs at boot or from the WebUI. Both require the module's normal init mount and network namespaces and the Action lock.

1. `check-stock` loads the kernel helper in mode 0 and removes it. It makes no firmware mounts or Wi-Fi changes. This is the first hardware milestone. Inspect the reported memory profile before proceeding. Loading even a check-only module can panic the kernel if its private structure assumptions are wrong.
2. `wifi-round-trip` temporarily swaps the driver and firmware, checks Wi-Fi, then immediately attempts stock restore. It leaves Wonder and the sharing provider unloaded. This step can crash the phone. It requires separate hardware testing after review of the stock results and calibration requirements.

The packaged enable action includes Wonder and the provider, so it is unsuitable for that initial trial. Keep discovery off until basic Wi-Fi, idle restart, suspend and stock restore are proven.

Build in the prepared workspace with `python3 scripts/package_ksu.py --runtime` after the EZJB build. Run `python3 tests/test_runtime.py` for offline verification. The build uses the captured stock MHI module in inputs/kiwi-mhi.ko for the controller lookup symbol version. No Samsung helper binaries, board data or regulatory database are included.
