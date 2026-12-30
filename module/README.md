# Quick Share with AirDrop for the OnePlus 13R

This experimental KernelSU module enables Mosey, the built-in Quick Share extension, so you can test AirDrop discovery on the OnePlus 13R. **Apple device detection and file transfers remain unverified.** The WebUI's **AirDrop ready** status means the local services are running.

The module requires **CPH2645 on OxygenOS 16.0.10.500(EX01)**. It keeps stock Wi-Fi at boot. Turning on AirDrop temporarily loads a ported Galaxy S24 Ultra Wi-Fi driver and firmware without flashing the phone. Switching disconnects Wi-Fi and can crash the phone or require a forced restart. Keep a recovery method available that works without Wi-Fi.

## Start and stop a session

1. Install the ZIP in KernelSU Manager, reboot and unlock the phone as the owner.
2. Turn on Wi-Fi and turn off hotspot and Wi-Fi Direct. Allow approximate location for Mosey in Android app settings so it can check the Wi-Fi country code.
3. Open the module WebUI, review any requested permissions and tap **Turn on AirDrop**. Open Quick Share when the WebUI reports **AirDrop ready**.
4. Close Quick Share and tap **Turn off AirDrop** to restore stock Wi-Fi. If the WebUI requests a reboot, restart Android before trying again.

Remove the module before updating OxygenOS. Android may retain Mosey's permission grants after removal.

## Module updates

KernelSU Manager checks GitHub Releases for new versions. Close Quick Share and turn off AirDrop before approving an update in Manager. Reboot after installation. Users on v1.0.0 need to install a newer ZIP manually once to enable update checks.

## Credits

- [thelok1s/mosey-extended](https://github.com/thelok1s/mosey-extended) inspired both Vivo projects below.
- [34306/AirDropVivoCN](https://github.com/34306/AirDropVivoCN) supplied the Mosey server, native library and service manifest.
- [HieuTrungMc/x300pro-cn-airdrop](https://github.com/HieuTrungMc/x300pro-cn-airdrop) supplied the launcher and service declaration probe.
- [dtechterminal/s23-ultra-tweaks](https://github.com/dtechterminal/s23-ultra-tweaks) supplied the Galaxy S24 Ultra firmware package and informed the switching design.
- [bushman74/SM-S928B-Kernel](https://github.com/bushman74/SM-S928B-Kernel) supplied the KIWI_V2 and Wonder sources. [OnePlusOSS](https://github.com/OnePlusOSS) supplied the OnePlus kernel and platform headers.

The ZIP includes the port patches, kernel ABI references, helper source code and both Vivo project licenses in `sources/`.
