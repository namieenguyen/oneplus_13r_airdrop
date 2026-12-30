# Quick Share with AirDrop for the OnePlus 13R

**Keep experimental discovery off.** Discovery on v0.2.3 and v0.2.4 crashed Wi-Fi firmware on the target phone. Both tests required forced restarts. The controls below describe the experimental workflow. A ready status does not establish that discovery is safe.

**Experimental v0.2.4 for CPH2645, OP5D3BL1, OxygenOS CPH2645_16.0.10.500(EX01) only.** This is a local test build. The ZIP has passed offline checks. Version 0.1.3 registered Mosey, loaded Wonder and the ported Wi-Fi driver, connected to Wi-Fi and restored stock Wi-Fi on this phone. No file transfer was independently verified. An OxygenOS network scheduler warning appeared during the earlier test, with no established cause. The radio test can disconnect Wi-Fi, cause a firmware or kernel crash, or reboot the phone. Save work first and have a recovery method independent of Wi-Fi. Do not use this on a device where an outage is unacceptable.

## Discovery and Wi-Fi on this build

**If the WebUI shows Reboot required, restart the phone from the Android power menu.** The module locks driver controls and stops renewing the sharing session. Do not try to unload Wonder manually. On v0.2.3 a firmware crash followed by a live unload left the phone unable to restart normally.

Version 0.2.4 limits 2.4 GHz Wonder discovery at 20 MHz to Wi-Fi 6 after automatic mode selection and at the final channel setup. The device trace confirmed HE20 on channel 6. Firmware still asserted during startup. The driver blocked Wonder rebinding as intended. A separate kernel fault occurred during runtime suspend after Wi-Fi recovery.

Version 0.2.3 introduced reconnection support that uses the previous 5 GHz frequency for one passive station scan during reconnection. The driver uses only a channel already present in the permitted scan list and consumes the hint once. Later scans use the ordinary policy. The module waits for reconnection before loading Wonder. It does not retain the network name or router address. A live radio test on the 13R rejoined channel 36 (5180 MHz) and remained connected with Wonder idle. The test restored stock Wi-Fi without starting discovery. Other channels, roaming and transfers remain unverified.

The first recorded firmware crash occurred on v0.2.1 after a live socket policy fix. The 13R reported a trap at offset 0x17dd28 in libmosey_daemon_ffi.so while creating an internal stream socket pair. Allowing this operation within the enforcing Mosey domain kept the server alive in a live test. The provider then requested channel 6. The donor driver requested EHT20 at 2437 MHz, and the stock WLAN.HMT.2.0-01788 firmware asserted during virtual interface startup. The specific cause of that assertion is still unknown.

Since v0.2.2 the driver requests 802.11ax for 2.4 GHz 20 MHz Wonder channels and removes the vendor initialization retry loop. Ordinary Wi-Fi negotiation stays unchanged. A driver swap still briefly interrupts Wi-Fi. If Wi-Fi had a link before startup, the module waits for association, requests one scan and tries to restore the stock driver if association fails. It stores only a marker for the original link. A later link loss without a recorded radio fault shows **Check session**. Close Quick Share before restoring stock Wi-Fi. Neither the startup check nor the WebUI guarantees a continuous connection during discovery. The module leaves all location permissions unchanged.

## What changes

The stock Google Quick Share extension, Mosey 1.0.864840262, already contains an AirDrop provider. OxygenOS disables its package in `/my_stock/etc/config/app_v2.xml`. On boot the module presents a read-only copy changing only that package's rule to enable. The original file remains on the partition. Android can then register the privileged app and apply the system's existing permission lists. Android can retain package state or app data.

KernelSU loads SELinux rules. NoMount Suite provides the native library and VINTF declaration under system_ext. On the 13R, NoMount showed the server under the unrelated replace_splash_logo_exec label even though the module copy had the correct mosey_server_exec label. The module keeps the server out of the global overlay. Only its launcher sees a read-only bind of the module's server directory at /system_ext/bin, in a private mount namespace. It checks file identity and the required label again after mounting. This does not authorize a splash-screen executable or change SELinux enforcement. No driver is loaded at boot. The module does not install an APK, change Google Play services flags, replace firmware or write to a system partition. Remove it and reboot **before any OTA**. The build checks guard the scripts. KernelSU can still apply the static files and policy whenever the module is enabled.

Version 0.1.2 adds same-domain process queries, thread creation and read access to Mosey's process metadata, including the executable link and memory maps used by the linker. It gives the server a separate label for writing to the already-open startup log. SELinux stays enforcing. The server's UID, group and capability checks are unchanged.

Version 0.1.3 adds read-only access to the Android service manager property area for the Mosey server. It allows following the Binder device symlink and traversing its directory. The module neither sets readiness properties nor changes app grants during installation.

Version 0.2.1 requests a two-minute temporary background exemption for the stock Mosey package on user 0 at startup. A session timer renews it once a minute while the same native server and provider respond. Turning off sharing stops renewal. The last exemption expires automatically within two minutes. No permanent battery setting changes. If Android rejects startup or the provider fails to respond, the module attempts to restore stock Wi-Fi.

## WebUI

In KernelSU Manager open Modules, select Quick Share and open **WebUI**. The page reads device status when opened, on return and every 12 seconds while visible. Tap the refresh icon for an immediate check. The page does not contact a remote server or display your network name or MAC address.

1. Turn on Wi-Fi and Bluetooth and close hotspot and Wi-Fi Direct sessions. If needed, tap **Review permissions** and review the exact requests for the owner profile. Granting does not start sharing. Grants may persist even if you uninstall the module.
2. **Turn on AirDrop** runs the preflight and starts the temporary driver in one operation. Only tap if you accept the risk of a Wi-Fi interruption, crash or reboot. Leave the page open while switching. The same build, file, driver and service checks run as in the Action flow.
3. With **AirDrop ready**, open Android Quick Share. To test a small file, set the nearby Apple device to Everyone for 10 Minutes. Only accept expected transfers. Restore your usual visibility afterward. A connected Wi-Fi link does not guarantee internet access or a successful AirDrop transfer.
4. Close Quick Share after all transfers finish. Tap **Turn off AirDrop** to restore the stock driver. A reboot always drops the temporary session. If the session is incomplete, use **Restore stock Wi-Fi**. The UI refuses to unload a busy or unrecognized driver.
5. Expand **Recent activity** for local boot and session logs, newest entry first. If the screen reports a driver conflict, reboot.

**AirDrop ready** means the driver and Wonder are loaded, the native service is registered and the owner profile's provider responded from a live Mosey process. Older versions could count a stale service record. **Sender idle** means the provider reports no active send operation. Neither status confirms iPhone discovery or a file transfer.

KernelSU's **Action** button remains a fallback. Its first press tests the server. Read the result before a second press within 60 seconds, which either approves the listed permissions or starts the experimental radio. During a session Action stops sharing.

The ZIP upgrades verified v0.1.0 through v0.2.3 installations. Only a verified v0.1.3 or v0.2.0 installation can stage an upgrade during an active session, and only under KernelSU's separate modules_update directory. Reboot to apply the update. No driver loads automatically.

## Recovery and diagnostics

If Wi-Fi fails or the script cannot verify the loaded driver, reboot. It will not force removal of a busy or unknown module. Disable or uninstall the module in KernelSU and reboot to drop the XML override, userspace files and policy. If Android cannot start normally, use the recovery or safe mode supported by your KernelSU build to disable modules.

For a startup error, the Action message now distinguishes an exited process, executable, SELinux domain, UID, group or capability mismatch, and a verified identity with no Binder service. The PID and exit status, when available, can help match the failure to Android's logs. The private `/dev/kiwi_mosey_13r/launch.log` captures server output until the next attempt or reboot. Avoid sharing it without checking for sensitive information.

Read `boot.log` and `action.log` under `/data/adb/modules/kiwi_mosey_13r/` as root. Keep the Action screen output for any loader errors. The boot log is replaced each boot. A missing filter suggests early mount timing or a policy error. A missing overlay or service suggests metamodule, SELinux, VINTF or app compatibility. A kernel load error or missing Wonder PHY means the radio test failed. Avoid repeating a crash.

## Trust and source

This build uses third-party binaries. File hashes pin the selected versions and cannot establish their safety. The launcher requests Android system UID/GID 1000, supplementary group inet and only NET_ADMIN and NET_RAW in an enforcing Mosey domain. OxygenOS has no dedicated service label, so this policy grants the server registration and the Mosey app lookup on the shared default Android service label. That permission covers other services with that label too. There is no permissive mode or broad app access to KernelSU.

* [34306/AirDropVivoCN](https://github.com/34306/AirDropVivoCN/tree/d38d17f8956844a07bc74c4642c6f7b2db620eca/on-device) supplies the Vivo Android 16 Mosey server, FFI library and manifest. Its PEACH driver, firmware, shim and application are excluded.
* [HieuTrungMc/x300pro-cn-airdrop](https://github.com/HieuTrungMc/x300pro-cn-airdrop/tree/ff7e1ad8fe869d7885d3e6c84afea016f2b0c383/module) supplies the launcher and service declaration probe. Their C sources and both repository licenses are in the archive. Third-party firmware-derived binaries retain their original terms. Keep this local test build private.
* The kernel modules are the workspace's Samsung SM-S928B-derived KIWI_V2 port and matching Wonder for the OnePlus .500 kernel. See the kernel build notes, verification report and port patch included under `sources/`. The original KIWI firmware stays in use. Its support for passthrough is unknown.

From the workspace root, rebuild the package with `python3 scripts/package_ksu.py` using the pinned checkouts and compiled modules. Run `python3 tests/test_ksu.py` with Linux BusyBox at `out/busybox` and the local phone fixtures. The upgrade test needs the v0.1.0 through v0.2.3 ZIPs in dist. Run `python3 tests/test_kiwi_rejoin.py` for the one-time channel hint and `python3 tests/test_provider.py` for Android provider checks. Run `python3 tests/test_mosey_startup.py` for explicit rule checks and simulated failures. The simulation uses temporary files and mocks for Android, service and kernel operations. Run `python3 tests/test_server_view.py` on Linux with unprivileged user namespaces enabled to test the real bind and isolation with simulated SELinux labels.

The WebUI uses the KernelSU exec callback protocol with a fixed command list and local assets. Install the locked test dependencies with `npm ci --prefix tests` and run `node tests/test_webui.cjs` from the workspace root. The test uses a simulated bridge and a local Chromium executable selected with `CHROME`.
