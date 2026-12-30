# Workspace layout and upstream sources

## Project files

| Path | Contents |
| --- | --- |
| [module/](../module/) | KernelSU module tree and [current release metadata](../module/module.prop) |
| [variants/ksu/](../variants/ksu/) | v0.2.4 KernelSU package sources and WebUI |
| [variants/runtime/](../variants/runtime/) | v0.3.1 package overlay for the v0.2.4 sources |
| [variants/ezjb/](../variants/ezjb/) | EZJB cold-boot bundle sources and integration notes |
| [kernel/](../kernel/) | Shared cache helper, provider ABI tables and sparse-checkout path lists |
| [patches/](../patches/) | Local patches for the pinned kernel and WLAN sources |
| [scripts/](../scripts/), [tools/](../tools/) | Build, packaging, verification and lab scripts |
| [tests/](../tests/) | Offline test programs, run from the workspace root |
| [inputs/](../inputs/) | Phone captures, firmware, downloaded archives and reference copies |
| [build/](../build/), [out/](../out/) | Local kernel builds, patched staging trees and test fixtures |
| [dist/](../dist/), [logs/](../logs/) | Release artifacts, verification reports and logs |

## Git checkouts

Each checkout has its own Git history and upstream remote. Packaging reads required donor files from those checkouts. The kernel build stages writable copies of the WLAN donor directories for local patches and build outputs. The root [vendor link](../vendor/) points to `source/vendor/vendor` for Kbuild.

| Local checkout | Usage | Pinned upstream revision |
| --- | --- | --- |
| [source/k13/](../source/k13/) | OnePlus .500 common kernel reference | [OnePlusOSS/android_kernel_common_oneplus_sm8650 @ cf7b6557](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8650/tree/cf7b6557b83690370e4c49cdc9b4d06c5e9d45bd) |
| [source/msm/](../source/msm/) | OnePlus .500 Qualcomm kernel with the local host compiler patch | [OnePlusOSS/android_kernel_oneplus_sm8650 @ 4139ca87](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8650/tree/4139ca875d04b0e983ff560324fffb2011241f25) |
| [source/vendor/](../source/vendor/) | OnePlus .500 platform drivers, headers and build files | [OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8650 @ f1700a36](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8650/tree/f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9) |
| [source/s24-sparse/](../source/s24-sparse/) | Samsung WLAN donor for the original port | [bushman74/SM-S928B-Kernel @ 161d1c5b](https://github.com/bushman74/SM-S928B-Kernel/tree/161d1c5bd64d9fd20e6b0af60cb840f50bd574cd/vendor/qcom/opensource/wlan) |
| [source/s24-ezjb/](../source/s24-ezjb/) | Samsung WLAN donor for EZJB | [bushman74/SM-S928B-Kernel @ f860a96d](https://github.com/bushman74/SM-S928B-Kernel/tree/f860a96daffcb5d6f88838478746119eda829127/vendor/qcom/opensource/wlan) |
| [source/references/pro/](../source/references/pro/) | Mosey launcher, service probe, their sources and license | [HieuTrungMc/x300pro-cn-airdrop @ ff7e1ad8](https://github.com/HieuTrungMc/x300pro-cn-airdrop/tree/ff7e1ad8fe869d7885d3e6c84afea016f2b0c383) |
| [source/references/ultra/](../source/references/ultra/) | Mosey server, FFI library, VINTF manifest and license | [34306/AirDropVivoCN @ d38d17f8](https://github.com/34306/AirDropVivoCN/tree/d38d17f8956844a07bc74c4642c6f7b2db620eca) |

## Archived and captured inputs

- [source/oplus/](../source/oplus/) is the extracted [OnePlus source archive](../inputs/archives/oplus.tar.gz). Its [revision record](../source/oplus/REVISION) identifies the historical snapshot. The WMI header used by the thread log also matches the blob at the .500 vendor pin. [Historical snapshot](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8650/tree/dda73f7205501c09f7d0f48fd5f6d7f4b2220ca7) · [.500 WMI header](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8650/blob/f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9/vendor/qcom/opensource/wlan/fw-api/fw/wmi_unified.h)
- [Firmware inputs](../inputs/firmware/s24-kiwi-c3-01013/) came from the [retained release archive](../inputs/archives/airdrop-S918WVLU8GZIF-2.tar.gz). File hashes and donor details are recorded in the [firmware notes](KIWI_FIRMWARE.md). [S23 Ultra port release](https://github.com/dtechterminal/s23-ultra-tweaks/releases/tag/payloads-S918WVLU8GZIF)
- The extracted [bc binary](../source/tools/usr/bin/bc) comes from the archived [Arch Linux bc 1.08.2-1 package](../inputs/archives/bc.pkg.tar.zst). The host test fixtures use BusyBox from the archived [CachyOS BusyBox 1.36.1-4.1 package](../inputs/archives/busybox.tar.zst). [GNU bc](https://www.gnu.org/software/bc/) · [BusyBox](https://busybox.net/)
- The [installer and SELinux parser copies](../inputs/references/) are KernelSU reference files. Their exact upstream revisions are unverified. [KernelSU](https://github.com/tiann/KernelSU)
- The browser test dependencies are pinned in the [npm lockfile](../tests/package-lock.json). [Playwright](https://github.com/microsoft/playwright) · [KernelSU](https://github.com/tiann/KernelSU)
- The remaining top-level files in [inputs/](../inputs/) and the modules in [inputs/deps/](../inputs/deps/) record the OnePlus phone's software and build interfaces. [Capture notes](THREAD_LOG.md)
