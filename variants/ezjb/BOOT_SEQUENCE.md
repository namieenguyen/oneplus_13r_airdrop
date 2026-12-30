# OnePlus 13R boot sequence and the Samsung KIWI port

**Keep stock Wi-Fi on the current boot setup.** A standard KernelSU module starts too late to replace the KIWI driver for this boot. Its blocking `post-fs-data.sh` is a possible point to investigate for firmware alone, but using it today would pair the Samsung firmware with the stock driver. We have no evidence that combination can complete calibration safely.

## Evidence from the phone

Read-only ADB inspection of CPH2645 / OP5D3BL1 on `CPH2645_16.0.10.500(EX01)`, SELinux enforcing. At inspection the phone had stock KIWI and CNSS2 loaded, Wonder absent, and Wi-Fi status `ok`. The installed v0.2.4 KernelSU module's boot log reported the app filter enabled and Wi-Fi untouched. No radio changes, module installs or reboots were performed.

The times are seconds since kernel boot from KernelSU's saved `/data/adb/ksu/log/dmesg.log` and `dmesg.old.log`. They exclude unrelated device logs. The two samples describe this configuration only.

| Event | Current | Previous |
| --- | ---: | ---: |
| CNSS platform probe complete | 2.373 | 2.387 |
| KIWI_V2 5.2.1.92C starts loading | 2.437 | 2.429 |
| CNSS defers driver registration for calibration | 2.439 | 2.432 |
| vendor.modprobe exits successfully | 7.418 | 7.459 |
| Android enters post-fs-data | 7.975 | 7.915 |
| KernelSU reports post-fs-data triggered | 8.738 | 8.668 |
| First observed AMSS lookup | 10.508 | 10.508 |
| QMI WLFW service connects | 11.000 | 10.994 |
| REGDB and bdwlan.b0c downloads | 11.021 / 11.033 | 11.017 / 11.029 |
| First observed PHY lookup | 11.077 | 11.076 |
| Calibration finishes | 19.456 | 19.462 |
| Second AMSS lookup | 19.713 | 19.716 |
| QMI WLFW reconnects | 20.336 | 20.322 |

### What controls the order

1. On the phone, `/vendor/etc/init/hw/init.qti.kernel.rc` lines 37–39 start the module loaders during early-init. `/vendor/bin/vendor_modprobe.sh` loads in parallel. KIWI depends on CNSS2. The post-fs action at line 63 waits for `vendor.all.modules.ready=1`. Holding up all vendor modules while waiting for KernelSU risks blocking boot.
2. OnePlus CNSS2 stores the driver's callbacks and schedules delayed work before returning from registration (`pci.c` lines 3824–3839). After calibration the work uses those saved callbacks (lines 3690–3744). Replacing a file on disk cannot change the loaded code. Unregistration waits for power-up and can hit a timeout assertion (lines 3851–3899). Do not unload the deferred driver.
3. The firmware filesystem mounts during `on fs` via `/vendor/etc/init/hw/init.target.rc` lines 102–104 and `/vendor/etc/fstab.qcom`. In the same init script lines 121–124, `on post-fs-data` writes 1 to `/sys/kernel/cnss/fs_ready`. CNSS2 posts the cold boot calibration event from `fs_ready_store` (`main.c` lines 4487–4518). The exact write time was not logged. Do not write to this node manually.
4. The KernelSU timestamp marks entry into the stage. Its saved logcat confirms invocation of the existing module script on both boots. Neither log establishes a guaranteed interval for a new script to finish before the vendor action. Sleeping until a timestamp, using a background process, or waiting for `service.sh`, boot completion or a Wi-Fi toggle cannot reliably control first use.

Source locations refer to `vendor/qcom/opensource/wlan/platform/cnss2/` in OnePlus revision `f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9`.

### What actually loads

AMSS and PHY were present under `/vendor/firmware_mnt/image/kiwi/` on the read-only modem filesystem with label `u:object_r:firmware_file:s0`. No other pair appeared at the checked firmware search paths. The kernel logged direct access errors and AMSS sysfs fallback on healthy stock boots. Both logs explicitly show ueventd finding the second AMSS there. Neither gives a definitive successful path for the first AMSS or the PHY. Init, ueventd and the root shell shared a mount namespace at inspection. Visibility of a future mount during early boot remains unverified.

The kernel's firmware path lists `/odm/etc/wifi` before the modem directory. The ODM tree contains the 88,768-byte board file and its own 24,278-byte regulatory database. The modem database has the same size and a different hash. Preserve both, all persistent calibration data and the OnePlus search order. Never overlay the entire KIWI directory.

| Stock file | SHA-256 |
| --- | --- |
| /vendor_dlkm/lib/modules/qca_cld3_kiwi_v2.ko | `e600a28ee8c4f5e3dd50b33237c278f776cce3d7d2cb4a58dde0e570f8825185` |
| /vendor_dlkm/lib/modules/cnss2.ko | `cfce73bc50da6461cf82828b0c53524a08a4962b230cb72a8108ad3a9f2ba241` |
| /vendor/firmware_mnt/image/kiwi/amss20.bin | `4d8b34c21ceef08924989b07227a73e345befcae871f876e492a5676481ecdbf` |
| /vendor/firmware_mnt/image/kiwi/phy_ucode20.elf | `83391711fa7cf125a8998f24bc2e87a82bd74d27e82600e4516d8f0f74898774` |
| /odm/etc/wifi/kiwi/bdwlan.b0c | `a5310f9dcf3600d402513148ac81d193ff785101d9f76af2354f65d079d8b7e4` |
| /odm/etc/wifi/kiwi/regdb.bin | `ef4332da4bffac47f1a6134c21816131a2a7242178c4482b3a96e09a5859836e` |
| /vendor/firmware_mnt/image/kiwi/regdb.bin | `2bc1e8f253b44f956508f1bff37373d92a836578ff442470a976e7d4a463e8bd` |

The stock AMSS is 6,352,960 bytes. The Samsung image adds 98,304 bytes. Both PHY files are 299,660 bytes but have different hashes. CNSS2 can reuse MHI allocations after first power-up and retain the PHY buffer (`pci.c` lines 2274 and 5194). We observed two AMSS lookups and only one PHY lookup. A live swap risks mixing versions or reusing an undersized allocation.

The root shell reported `6.1.141-android14-6-g84168689-ab64213306` through `uname -r`. The kernel release in `/proc/sys/kernel/osrelease` agrees with `/proc/version` and the prepared build, `6.1.141-android14-11-o-g41d58e50fc53`. The offline guard uses the latter, as does the installed module. Boot-state properties also disagreed with `/proc/bootconfig`. Neither confirms support for a temporary test boot.

## Recommended test design

1. Establish a recovery route independent of Android, ADB, Wi-Fi and KernelSU. Verify a one-time stock boot and return to stock before trying any replacement. Temporary boot support has not been demonstrated on this device.
2. First rehearse with stock files only. Trace the script's completion, vendor `fs_ready` action and successful AMSS and PHY resolutions in the loaders' mount namespaces. Require a deterministic order enforced by init. A successful timing sample alone is insufficient.
3. For the full port, a dedicated test boot must select the 139P module before vendor.modprobe can load KIWI and make the matching AMSS and PHY available before calibration. With separate stages, prevent calibration if either stage fails and return to an independent stock boot. The existing single-stage helper requires all three files before CNSS2 and will refuse standard KernelSU timing. A split design would need its own implementation and tests.
4. Keep the modem partition, board data and SELinux policy intact. Verify file identities and labels, firmware authentication, calibration and the full QMI build ID through both radio starts. Then check basic Wi-Fi, suspend and recovery with Wonder absent. Stop on any mismatch or fault. The existing Wonder guard only runs after firmware startup and cannot protect calibration.

No Samsung firmware was loaded. This check establishes boot order, not firmware acceptance or a fix for the previous discovery crashes.
