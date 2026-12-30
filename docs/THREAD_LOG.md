# OnePlus 13R Quick Share and AirDrop work log

**Last device check, 30 December 2026, 16:01 ICT (UTC+7)**

**Keep experimental discovery off.** The phone recovered on its original Wi-Fi driver. The last two discovery tests crashed the Wi-Fi firmware and required authorized forced restarts. The most recent build fixed channel selection and prevented Wonder from rebinding after the fault. The firmware crash persisted.

This log summarizes [ADB NativeWonder support check](t3-thread://v2/c46e6654-7594-4bd7-8feb-0d546f416163/7b005874-58d7-4275-97be-04f24c16971f). It includes the live tests that took place after the v0.2.4 archive and its bundled documentation were created. Use this log for the latest test results.

## Device and baseline

- OnePlus 13R CPH2645 / OP5D3BL1, Snapdragon 8 Gen 3, OxygenOS CPH2645_16.0.10.500(EX01), Android 16. Kernel `6.1.141-android14-11-o-g41d58e50fc53`, ARM64. ADB with KernelSU root was available.
- Stock Qualcomm KIWI_V2 driver `5.2.1.92C`. The phone supported module loading and included cfg80211 and mac80211. The initial checks found no usable NativeWonder, Wonder module, Wondertap device or native Mosey server. OxygenOS shipped the Mosey APK and disabled it in its package filter.
- We compared published Wi-Fi sources for OnePlus 12, Ace 3 Pro, Ace 5 and this device. Those trees matched. The S24 Ultra used the same chipset family with a newer driver and Wondertap support. We selected the Android 16 donor `5.2.1.110C-260325A`. Matching chipset names alone did not establish firmware compatibility.

## Work in order

All stages below took place on 30 December 2026 in Vietnam local time. Times in the kernel excerpts use uptime or UTC where indicated.

### Port and initial package

1. Captured the stock kernel configuration, driver, dependencies, exported symbols, APK and package filter under [inputs](../inputs/). Built the port offline before making any device changes.
2. Used the OnePlus kernel and platform interfaces with the Samsung WLAN source. Added a platform child for Wondertap and compiled [KIWI](../dist/qca_cld3_kiwi_v2.ko) and [Wonder](../dist/wonder.ko). Checked architecture, kernel version, symbol imports and version records. Some reference CRCs also served as build inputs. The checks could not establish runtime compatibility.
3. Reviewed [AirDropVivoCN](https://github.com/34306/AirDropVivoCN) and [x300pro-cn-airdrop](https://github.com/HieuTrungMc/x300pro-cn-airdrop). Adapted the Mosey userspace components and launch helpers for the existing OnePlus app. The module checks the exact target build and stock file hashes. The experimental driver swap is session-only. No firmware was flashed or replaced.

### KernelSU releases

| Version | Change and observed result |
| --- | --- |
| 0.1.0 | Packaged the systemless app filter, native service, drivers and Action control. NoMount presented the server with the wrong executable label. |
| 0.1.1 | Used a private mount namespace and explicit permission confirmation. The server then entered the intended SELinux domain. Scheduling and process-directory access denials remained. |
| 0.1.2 | Scoped policy changes and clearer startup checks verified the server identity. Binder registration still stalled because the server could not read the service manager readiness property. |
| 0.1.3 | Allowed the needed property read. Installed with `ksud module install` and rebooted. Verified Binder registration, driver loading, Wonder binding and stock Wi-Fi restoration. See the [device check](../dist/device-check-v0.1.3.txt). |
| 0.2.0 | Added the KernelSU WebUI with controls, permission review, connection status and recent logs. A random JPEG opened Quick Share. Android blocked the background sharing provider and a stale service record made the UI report it as running. |
| 0.2.1 | Added a temporary session-scoped background exemption, renewal and checks for a live provider. Verified renewal. Discovery began, then the native service hit SIGTRAP during channel preparation. A scoped rule for an internal socket pair resolved that crash in a live test. Wi-Fi firmware then asserted during channel 6 startup. |
| 0.2.2 | Built offline first, then installed and rebooted on request. Included the socket fix, requested HE20 for 2.4 GHz Wonder, removed initialization retries and added rollback. The port failed to rejoin the 5180 MHz network and rolled back to stock successfully. |
| 0.2.3 | Added a single passive scan on the previous permitted 5 GHz frequency. A reconnection-only test rejoined channel 36 and remained connected with Wonder idle. A later discovery test still sent firmware mode 31 and crashed. See the first recovery below. |
| 0.2.4 | Capped the translated channel mode and final start parameters. Added a persistent fault flag for the loaded driver, blocked Wonder rebinding and disabled live recovery on fault. Offline tests passed. Installed with ksud, verified staged files and rebooted. Live discovery confirmed mode 21 while reproducing the assertion. |

### Discovery failures and recovery

- **v0.2.3** reached `DISCOVERING`. Automatic mode selection had overridden the earlier HE request. The firmware received EHT20 mode 31 at 2437 MHz. After the assertion, Android retained a stale Binder entry and the driver rebound Wonder. Removing Wonder blocked in `rtnl_lock` during notifier teardown. Normal reboot requests stalled with pending writes. An authorized forced restart restored stock Wi-Fi.
- **v0.2.4 at 15:54 ICT** started with a healthy port at 5180 MHz. Quick Share opened with one random JPEG. The firmware received HE20 mode 21 on channel 6. About 176 ms later the Wonder virtual interface failed to start. The firmware reported `cmnos_thread_patch.c:1240`, line 11133, the same assertion as before. The native server process survived, but the engine stopped. The provider returned to idle with zero targets and zero transfers.
- The fault guard worked. The WebUI required a reboot and the driver refused to rebind Wonder. No live unload was attempted. A separate kernel fault occurred during runtime suspend in `pmo_tgt_send_action_frame_pattern_req+0x28`. Both normal reboot paths stalled with F2FS writeback pending. The evidence does not establish what caused the storage stall. See [the diagnostic excerpts](../logs/discovery-v024.txt).
- After explicit approval for a second forced restart, Android booted and the phone was unlocked and reconnected. The original driver, firmware, APK and active v0.2.4 package passed integrity checks. Stock Wi-Fi rejoined 5180 MHz, obtained IPv4 and passed Android internet validation. The data volume mounted read-write. The filtered boot log showed 51 successful F2FS recovery records and no matching errors. Lost unsaved writes remain possible.

## Offline review of the discovery crashes

**No release has demonstrated successful Wonder channel startup on this phone.** The first recorded firmware assertion was on v0.2.1 after the live socket policy fix. The last two builds made it easier to reach the same operation. They also exposed different failures during recovery.

### What changed between tests

All nine ZIPs matched their adjacent checksums. Comparing the unpacked KIWI and Wonder binaries gives these SHA-256 prefixes. The server and FFI library were identical across all nine ZIPs.

| Release | KIWI | Wonder | What the test reached |
| --- | --- | --- | --- |
| v0.1.0–v0.2.1 | `a59b334bc2ca` | `2928893c9dc9` | Early tests stopped at setup, idle operation or a blocked provider. With the socket fix, v0.2.1 reached channel 6 and firmware asserted. |
| v0.2.2 | `95e787013b6b` | `16fb5be67db1` | Station rejoin failed. Rollback happened before discovery. |
| v0.2.3 | `d263abaa028e` | `16fb5be67db1` | Rejoin and idle operation succeeded. Discovery failed with EHT20, mode 31. |
| v0.2.4 | `0c32ee37057e` | `e6e5365f12de` | Discovery failed with HE20, mode 21. The new guard blocked rebinding after recovery. |

The one-time scan was absent in v0.2.1. Mode 31 was absent from the captured v0.2.4 channel start. Neither is required to reproduce the failure. Only v0.2.4 has a timestamped discovery excerpt here. The earlier outcomes come from the recorded device checks and work log.

### What crosses the firmware boundary

Wonder opens a [passthrough adapter](../out/wlan/qcacld-3.0/core/hdd/src/wlan_hdd_wondertap.c). The [MLME mapping](../out/wlan/qcacld-3.0/components/mlme/core/src/wlan_mlme_vdev_mgr_interface.c) translates host mode 17 (`QDF_PASSTHRU_MODE`) into virtual interface type 9, subtype 0. The [WMI encoder](../out/wlan/qca-wifi-host-cmn/wmi/src/wmi_unified_tlv.c) writes this type in the **create** command. The later **start** command selects a channel mode. Switching from 31 to 21 leaves the interface type unchanged. The trace shows interface ID 3, a separate identifier.

Disassembly of `vdevmgr_mlme_ext_hdl_create` in all four distinct KIWI binaries confirms the mode 17 branch selects type 9. The phone's stock driver stops at mode 16. The [OnePlus WMI header](../source/oplus/vendor/qcom/opensource/wlan/fw-api/fw/wmi_unified.h) matches the pinned .500 Git blob and lists types through 8. The [donor header](../out/wlan/fw-api/fw/wmi_unified.h) adds `WMI_VDEV_TYPE_WIFI_PASSTHRU` (9). The donor also extends the fixed create and start structures. These are host-side differences. The capture contains no firmware capability report for type 9 or complete command dump.

The strongest lead is a mismatch between this passthrough startup sequence and stock `WLAN.HMT.2.0-01788`. The [Vivo reference](../source/references/ultra/on-device/README.md) reports a comparable assertion with mismatched firmware on a different chipset. That cannot establish KIWI support. A particular command field or concurrent 5180 MHz station and 2437 MHz Wonder operation could still matter. The report alone cannot identify the failing firmware check.

### How to read the v0.2.4 errors

The [kernel excerpt](../logs/discovery-v024.txt) records the wait failure 175.6 ms after the start log and the assertion report 420.1 ms after it. The report timestamp tells us when the host printed the assertion. Firmware failure can already have interrupted the wait.

The [firmware-down handler](../out/wlan/qcacld-3.0/core/hdd/src/wlan_hdd_driver_ops.c) calls `qdf_complete_wait_events()`. An offline harness exercised the driver's [event functions](../out/wlan/qca-wifi-host-cmn/qdf/linux/src/qdf_event.c) and [error conversion](../out/wlan/qca-wifi-host-cmn/qdf/linux/src/qdf_status.c) with simulated completion, firmware-down and timeout. Normal completion returned 0. Forced completion reproduced status 5 (`QDF_STATUS_E_FAULT`) and Linux error −14 (`-EFAULT`). Expiry of the 10-second wait returned 15 and −110. The observed pair fits an interrupted wait. Extending the timeout would not address that path.

The later v0.2.4 kernel fault occurred about 654 ms after driver reinitialization. In the packaged module, `pmo_tgt_send_action_frame_pattern_req+0x28` loads a callback from the power management context returned by `wlan_objmgr_psoc_get_comp_private_obj`. The fault occurred **before** the callback check or call. The excerpt lacks the register values needed to determine why the context was invalid. The v0.2.3 unload stall and the delayed storage writes remain separate recovery observations.

**Keep discovery off.** The most useful next evidence is a decoded assertion for this exact firmware build or a known-working KIWI_V2 passthrough trace with matching firmware, including interface creation, channel start and station state. For recovery, inspect the full saved kernel fault registers and power management context lifetime across restart. No additional device test was run for this review.

## Last known state and open questions

The module remained installed with sharing off. Wonder, the native server and the provider were inactive. SELinux remained enforcing. Fine, coarse and background location permissions for Mosey remained ungranted at the user's request. No image was sent. No Apple device was available to verify discovery or a transfer.

The firmware assertion persists with both channel modes. The underlying passthrough compatibility problem and the runtime suspend fault remain unresolved. Investigate both offline before another live attempt. A green WebUI status indicates local service readiness only.

## Project map

- [Kernel build notes](../README.md), [module guide](../variants/ksu/README.md), [patches](../patches/), [scripts](../scripts/), [tests](../tests/) and [WebUI](../variants/ksu/webroot/)
- [Nine release archives and checksums](../dist/), [kernel verification](../dist/verification.txt), [build and test logs](../logs/) and [generated builds and fixtures](../out/)
- The kernel trees, vendor and donor code and both reference projects are listed in the [source inventory](SOURCES.md). The existing host compatibility edit in `source/msm/tools/lib/bpf/libbpf.c` is preserved.

The project moved from the T3 scratch directory to `/home/namie/oneplus_13r_airdrop`. Local build references were relocated. Historical logs and already-built artifacts may still show the original build path. The project contains device captures and third-party binaries. Review these before sharing it.
