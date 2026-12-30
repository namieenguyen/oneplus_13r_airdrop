# KIWI_V2 firmware for Wonder discovery

**Best candidate found on 30 December 2026** — `WLAN.HMT.2.0.c3-01013` from the Galaxy S24 Ultra firmware set used by the Galaxy S23 Ultra AirDrop port. A tester reported end-to-end sharing on the S23 Ultra. Compatibility with the OnePlus 13R CPH2645 remains unknown. Keep discovery off.

## Evidence and provenance

1. [Samsung lists AirDrop support for the S24 series](https://news.samsung.com/us/samsung-continues-expanding-one-ui-8-5-beta-program-more-galaxy-devices/). The [port guide](https://github.com/dtechterminal/s23-ultra-tweaks/blob/c08e38526512ef07d2a64e9b3aa48965f4d94cd6/docs/GUIDE.md) identifies the S24 Ultra as its KIWI driver and firmware donor.
2. The [S23 Ultra tester](https://github.com/dtechterminal/s23-ultra-tweaks/issues/123) reported successful Apple sharing with v1.8.22. The [v1.8.22 download manifest](https://github.com/dtechterminal/s23-ultra-tweaks/blob/v1.8.22/device/tweaks.sh#L127-L128) pins [airdrop-S918WVLU8GZIF-2.tar.gz](https://github.com/dtechterminal/s23-ultra-tweaks/releases/tag/payloads-S918WVLU8GZIF). The downloaded archive matched both the manifest and GitHub release digest, SHA-256 `deed1ee54334dbbf6086d2aa0d194183006826913a662900377f3760d7966e1c`. The release name identifies the S23 target. The [maintainer's build notes](https://github.com/dtechterminal/s23-ultra-tweaks/blob/c08e38526512ef07d2a64e9b3aa48965f4d94cd6/AGENTS.md#L13-L14) identify S928BXXU6EZJB as the S24 source. The files have not been independently compared with a Samsung OTA.
3. Local inspection of the archive found driver `5.2.1.139P-260723A` with `wlan_hdd_wondertap_init`. The firmware reports variant `7850.wlanfw.eval_v2_TOQ` and version `WLAN.HMT.2.0.c3-01013-QCAHMTSWPL_V1.0_V2.0_SILICONZ-1.168922.80.191481.3`. Support is inferred from the working combination. The version string alone does not establish support.

Only the three firmware files were retained in the [offline candidate directory](../inputs/firmware/s24-kiwi-c3-01013/). Verify them against [SHA256SUMS](../inputs/firmware/s24-kiwi-c3-01013/SHA256SUMS) from that directory with `sha256sum -c SHA256SUMS`. No donor modules or scripts were run. The v0.2.4 KernelSU ZIP remains unchanged. The separate [v0.3.0 runtime experiment](../variants/runtime/README.md) includes AMSS and PHY only.

| File | Bytes | Purpose |
| --- | ---: | --- |
| amss20.bin | 6,451,264 | Main Wi-Fi firmware |
| phy_ucode20.elf | 299,660 | PHY microcode from the same archive |
| regdb.bin | 24,278 | Donor regulatory database, retained for comparison only |

A separate [S24 Ultra vendor snapshot](https://github.com/samsung-sm8650/proprietary_vendor_samsung_e3q/tree/f749124168e947696be67730d5343b6da5495a02/proprietary/vendor/firmware/kiwi) from S928BXXS6DZF2 contains `WLAN.HMT.2.0.c3-00424.1`. Its main image differs from the tested port's image. No equivalent test report was found for that exact file.

## What matters for the 13R

The [EZJB port](../variants/ezjb/README.md) pairs the new driver and firmware in a separate experimental archive. The [ADB boot investigation](../variants/ezjb/BOOT_SEQUENCE.md) documents the stock files and why a KernelSU module alone cannot stage the full port at boot. The following comparisons refer to the v0.2.4 baseline.

- Our driver is `5.2.1.110C-260325A` with stock `WLAN.HMT.2.0-01788`. Compare the two drivers' passthrough create and start commands before attributing the [assertion](../logs/discovery-v024.txt) solely to firmware. The two firmware versions are on different branches.
- The [Samsung port](https://github.com/dtechterminal/s23-ultra-tweaks/blob/c08e38526512ef07d2a64e9b3aa48965f4d94cd6/device/tweaks.sh#L766-L795) needed firmware buffer reallocation. [OnePlus CNSS2](../source/vendor/vendor/qcom/opensource/wlan/platform/cnss2/pci.c#L2273) also supports reuse after startup, and the captured stock CNSS2 module contains the corresponding log string. Stock buffer sizes and reuse behavior on this phone are unverified. Avoid a live firmware swap.
- The [S23 port reports a Gen3 request failure](https://github.com/dtechterminal/s23-ultra-tweaks/blob/c08e38526512ef07d2a64e9b3aa48965f4d94cd6/src/bwfix/bwfix.c#L3-L6) at `cmnos_thread_patch.c:1269`. The 13R logged line 1240 in a different firmware build. The OnePlus .500 [KIWI description](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8650/blob/f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9/vendor/qcom/proprietary/wlan-devicetree/pineapple-kiwi-cnss.dtsi#L62) selects PCIe controller 0, whose [base bandwidth table](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8650/blob/f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9/kernel_platform/qcom/proprietary/devicetree/qcom/pineapple-pcie.dtsi#L50-L61) includes Gen3. The 13R excerpt has no bandwidth rejection. During ADB inspection, the root port and KIWI endpoint advertised 8 GT/s ×2 and operated at 5 GT/s ×1. The live bandwidth table had three entries. Behavior under Samsung firmware remains untested.
- Preserve OnePlus board data, calibration and regulatory settings. The S23 port uses a different kernel, firmware path and platform integration. Nothing in this search establishes that its helper modules, regulatory database or firmware are safe to deploy on the 13R.
