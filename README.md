# OnePlus 13R KIWI_V2, Wonder and Quick Share

The first release target is [v1.0.0, version code 10000](module/module.prop). GitHub Actions checks and builds the current module, and uploads the ZIP and checksum on `main`. Pushing a version tag that matches `module.prop`, such as `v1.0.0`, publishes those files to GitHub Releases after the checks pass. [Workflow](.github/workflows/module.yml)

To package locally, run `bash scripts/sources.sh --release`, `bash tools/kernel.sh` and `python3 scripts/package_ksu.py --release`. The packager expects the pinned firmware archive at `inputs/archives/airdrop-S918WVLU8GZIF-2.tar.gz`. [Build inputs](docs/SOURCES.md) · [Module guide](module/README.md)

**v0.3.1 installed** — The [KernelSU upgrade and reboot](logs/kiwi-install-v031-500.txt) passed on the 13R. The [installed discovery test](logs/kiwi-discovery-installed-v031-500.txt) used the WebUI commands over ADB. Wonder stayed up for 17.63 seconds, TX rose from 4 to 170 and RX stayed at zero. The OnePlus scheduler logged an RTNL warning during driver startup. Stock 92C reconnected at 5180 MHz with sharing off. The graphical WebUI, Apple peer detection and file transfers remain unverified.

**v0.3.1 discovery retry** — With the [scoped Mosey policy](variants/runtime/tun.rule) and temporary approximate location, [the ADB trial](logs/kiwi-wonder-tun-500.txt) showed one 17.08-second Wonder channel session. All 15 samples reported discovery and an open TUN descriptor. Automatic cleanup restored stock Wi-Fi. The [experimental ZIP](dist/runtime/QuickShare-AirDrop-13R-CPH2645-500-v0.3.1.zip) includes the cleanup and checks for location before switching. No Apple peer or transfer was verified. See [scope and risks](variants/runtime/README.md).

**First channel startup on Samsung 139P and c3-01013** — In the [temporary discovery test](logs/kiwi-wonder-discovery-500.txt), Wonder reached UP six times on 2437 MHz HE20 in a single Quick Share session. The previous firmware assertion did not recur. SELinux denied Mosey access to `/dev/tun` four times. No Apple peer or transfer was verified. Two interfaces remained after dismissal and needed explicit cleanup before stock Wi-Fi could be restored. Keep discovery off outside controlled tests.

The [DDR reuse review](variants/runtime/DDR_REVIEW.md) explains why the first on-demand firmware trial keeps fresh DDR allocation even though the 13R and S23 reference report matching sizes.

**On-demand experiment v0.3.0** — The [Wonder idle test](logs/kiwi-wonder-idle-500.txt) passed on the 13R with Samsung 139P and c3-01013. Wonder stayed bound and Wi-Fi was connected at 5180 MHz at all 13 checks over 130.48 seconds. Stock 92C and 01788 were restored. Both this test and the [Wi-Fi-only trial](logs/kiwi-wifi-round-trip-500.txt) logged a vdev(0) state error during stock restoration. Only the earlier trial logged an RTNL warning.

The [stock-only memory check](logs/kiwi-stock-memory-500.txt) and both firmware checks passed. The installed v0.2.4 module stayed in place. The full [KernelSU ZIP](dist/runtime/QuickShare-AirDrop-13R-CPH2645-500-v0.3.0.zip) and WebUI remain untested with this pair. See the [runtime design](variants/runtime/README.md).

**Boot check on the connected 13R** — [ADB findings](variants/ezjb/BOOT_SEQUENCE.md). Stock KIWI loads about six seconds before KernelSU enters post-fs-data. This rules out a standard KernelSU overlay for the separate cold-boot bundle.

**New offline port** — [EZJB build and integration notes](variants/ezjb/README.md). Run `bash scripts/build_ezjb.sh` in this prepared workspace to build the 139P driver, Wonder 1.6.5 and a separate cold-boot bundle with the S24 Ultra AMSS and PHY firmware. It has no installer. Hardware compatibility is unverified. The v0.2.4 notes and build below describe the previous driver.

**Keep experimental discovery off.** Both v0.2.3 and v0.2.4 crashed Wi-Fi firmware during discovery and required forced restarts. The [offline review](docs/THREAD_LOG.md#offline-review-of-the-discovery-crashes) traces the first recorded assertion to v0.2.1 and explains why idle Wi-Fi tests succeeded.

**Experimental v0.2.4.** See the [KernelSU guide](variants/ksu/README.md) for the separate Quick Share ZIP, risks and recovery. The target is CPH2645 on OxygenOS 16.0.10.500(EX01), arm64, kernel `6.1.141-android14-11-o-g41d58e50fc53`. The running KIWI_V2 host driver reports 5.2.1.92C. Its original SHA-256 is `e600a28ee8c4f5e3dd50b33237c278f776cce3d7d2cb4a58dde0e570f8825185`.

The two ELF modules in [dist](dist/) are a test port of the Samsung S24 Ultra driver and its matching Wonder implementation. Version 0.2.3 rejoined a 5180 MHz network in a temporary test and stayed connected with Wonder idle. The stock driver was then restored. The original firmware remains in place.

## Source and changes

The [workspace layout and source inventory](docs/SOURCES.md) lists the local module variants, the pinned upstream checkouts and the provenance of offline inputs.

* [OnePlus .500 Qualcomm kernel](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8650/tree/4139ca875d04b0e983ff560324fffb2011241f25) and [platform headers](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8650/tree/f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9) supply the kernel, CNSS and IPA interfaces. The build merges OnePlus's GKI defconfig and Pineapple vendor fragment. The running kernel's configuration alone omits vendor Wi-Fi settings.
* [Samsung SM-S928B source import](https://github.com/bushman74/SM-S928B-Kernel/tree/161d1c5bd64d9fd20e6b0af60cb840f50bd574cd/vendor/qcom/opensource/wlan) supplies qcacld 5.2.1.110C-260325A, its common Wi-Fi code, firmware API headers and Wonder. This is a Samsung-derived driver using OnePlus platform interfaces. It does not preserve every OxygenOS Wi-Fi customization.
* [Port patch](patches/kiwi-wondertap.patch) replaces Samsung's CNSS callback registration and device-tree lookup with a Linux platform child named `kiwi-wondertap`. It retains Wondertap version negotiation, checks the IPA and Wi-Fi device-tree IOMMU groups locally, and fixes incompatible enum comparisons and logging formats in the donor. The build selects Qualcomm's KIWI_V2 profile, passthrough support, OnePlus platform headers and the donor's non-Samsung HDM option. The matching Wonder module is required for this platform binding.
* [Wonder discovery patch](patches/kiwi-wondertap-he.patch) requests 802.11ax instead of 802.11be on 2.4 GHz 20 MHz Wonder channels and returns the first initialization error. The older driver triggered a firmware assertion during channel 6 startup. Firmware passthrough compatibility remains unverified.
* [5 GHz rejoin patch](patches/kiwi-rejoin.patch) uses a single 160 ms passive scan on the former station frequency when that frequency is in the filtered scan list. KernelSU passes only the frequency to the temporary driver. The hint never changes country settings or adds channels.
* [Wonder recovery patch](patches/kiwi-wonder-recovery.patch) caps the translated 2.4 GHz Wonder EHT20 request to HE20 and checks the final vdev start and restart parameters. The firmware mode is 21 for HE20. A firmware down event, subsystem recovery or failed Wonder vdev wait sets a read-only fault flag for the lifetime of the driver. The driver refuses to bind Wonder again after a fault. KernelSU then requires a reboot for recovery. Run `python3 tests/test_wonder_recovery.py` to check these changes offline.
* [Host-only patch](patches/host-const.patch) adjusts the const qualifier used with the build host's C library. The local build uses Clang/LLD 23, CFI and module versioning, with LTO disabled. The phone reports different compilers in its kernel release text and saved configuration. The output is unsigned and lacks module BTF because a complete linked kernel image was unavailable.

## Verification

[Verification summary](dist/verification.txt) and per-symbol tables for [KIWI](dist/qca_cld3_kiwi_v2.tsv) and [Wonder](dist/wonder.tsv) distinguish stock-only CRCs, regenerated ones and those present in both. Empty evidence is marked with a dash. The checks compare the actual phone's exported symbol names, ELF imports, version records, release and driver markers. The build uses a **partial** Module.symvers reconstructed from the captured stock modules and compiled OnePlus kernel objects. It conservatively marks all entries GPL-only. Matching a CRC used as build input is not independent evidence. Independent checks use Kbuild's provider object metadata, including cfg80211, mac80211, CNSS2 and IPA.

The [v0.2.4 device trace](logs/discovery-v024.txt) confirms HE20 on channel 6 and a firmware assertion during Wonder startup. Compatibility with WLAN.HMT.2.0-01788 remains unresolved. No AirDrop transfer succeeded in these tests. Only the KernelSU ZIP includes Mosey userspace components. Neither build includes firmware.

## Build again locally

Run `bash rebuild.sh` in this directory. It uses existing read-only captures in `inputs/`, the pinned trees in `source/`, and the workspace-local bc tool. It makes no ADB calls. It will fetch the source trees if absent. Dependencies include Linux, Git, Python 3, GNU make, patch, LLVM/Clang, kmod, flex, bison, bc, pahole, OpenSSL, libelf and zlib development headers. To apply a changed source patch, move the previous `out/wlan` staging directory aside first. To repeat only the checks, run `python3 scripts/verify.py` and `(cd dist && sha256sum --check SHA256SUMS)`.
