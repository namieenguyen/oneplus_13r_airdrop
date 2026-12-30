# Quick Share with AirDrop for the OnePlus 13R

This experimental KernelSU module lets you test AirDrop sharing through Quick Share on the OnePlus 13R. It enables **Mosey**, the Quick Share extension that OxygenOS ships disabled, and adds the Wi-Fi support needed to look for nearby Apple devices.

**Apple device detection and file transfers are still unverified.** In a v0.3.1 test on the 13R, Quick Share started discovery and the phone reconnected to stock Wi-Fi after the session ended. The test used WebUI commands over ADB. The **AirDrop ready** message only confirms that the local services are running.

## How it works

- **At boot**, the module enables the built-in Mosey app and leaves the OnePlus Wi-Fi driver and firmware in place.
- **When you turn on AirDrop**, the module temporarily loads a ported Galaxy S24 Ultra Wi-Fi driver and firmware, starts the Wonder wireless interface, and connects Mosey to Quick Share. The firmware files are mounted from RAM. Nothing is flashed.
- **When you turn it off**, the module stops the sharing services and tries to restore the original driver and firmware. If it detects a radio fault or cannot safely finish the switch, it blocks further attempts until you reboot.

## Compatibility and risks

The [installer](module/customize.sh) checks for a **OnePlus 13R CPH2645 (OP5D3BL1)** running **OxygenOS 16.0.10.500(EX01)** with KernelSU and BusyBox. It also checks the [exact kernel, stock files and SELinux state](module/target.sh). Other models and OxygenOS builds are unsupported.

> [!WARNING]
> Switching drivers disconnects Wi-Fi and can crash the phone. Earlier discovery tests required forced restarts. Save your work and make sure you can recover the phone without Wi-Fi. Remove the module before updating OxygenOS.

## Install and test

1. Download the module ZIP and its SHA-256 checksum from [Releases](https://github.com/namieenguyen/oneplus_13r_airdrop/releases). Verify the ZIP, install it in KernelSU Manager, then reboot.
2. Unlock the phone as the owner. Turn on Wi-Fi and turn off hotspot and Wi-Fi Direct.
3. Allow **approximate location** for Mosey in Android app settings so it can check the Wi-Fi country code. Open the module WebUI and review any other permissions it requests. Android may retain these grants after uninstall.
4. Tap **Turn on AirDrop**. When the WebUI says **AirDrop ready**, open Quick Share to test discovery.
5. Close Quick Share before tapping **Turn off AirDrop**. If the WebUI requests a reboot, restart Android before trying again.

## Updates

Starting with **v1.0.1**, KernelSU Manager can check for new releases automatically. If you're on v1.0.0, install the newer ZIP manually once to enable update checks.

When Manager offers an update, close Quick Share and turn off AirDrop first. Review the changelog, approve the update in Manager and reboot. The module never downloads or installs code at boot.

## Credits

Both [AirDropVivoCN](https://github.com/34306/AirDropVivoCN) and [x300pro-cn-airdrop](https://github.com/HieuTrungMc/x300pro-cn-airdrop) credit **[thelok1s/mosey-extended](https://github.com/thelok1s/mosey-extended)** as their inspiration. This OnePlus port combines components from those projects with work from the Galaxy S23 Ultra AirDrop port.

| Project | Contribution to the OnePlus 13R port |
| --- | --- |
| [34306/AirDropVivoCN](https://github.com/34306/AirDropVivoCN) | Mosey server, native library and Android service manifest |
| [HieuTrungMc/x300pro-cn-airdrop](https://github.com/HieuTrungMc/x300pro-cn-airdrop) | Mosey launcher and service declaration probe |
| [dtechterminal/s23-ultra-tweaks](https://github.com/dtechterminal/s23-ultra-tweaks) | Galaxy S24 Ultra firmware package and reference design for switching firmware on demand |
| [bushman74/SM-S928B-Kernel](https://github.com/bushman74/SM-S928B-Kernel) | Galaxy S24 Ultra sources for the KIWI_V2 Wi-Fi driver and Wonder |
| [OnePlusOSS](https://github.com/OnePlusOSS) | OnePlus SM8650 kernel, platform drivers and headers |

The [source inventory](docs/SOURCES.md) records the exact revisions. The [firmware notes](docs/KIWI_FIRMWARE.md) trace the two firmware files to the S23 Ultra project's release archive.

## Build from source

The [release workflow](.github/workflows/module.yml) lists the Linux build dependencies and publishes the ZIP and checksum for tags matching [module.prop](module/module.prop). For a local build, save [the pinned firmware archive](https://github.com/dtechterminal/s23-ultra-tweaks/releases/download/payloads-S918WVLU8GZIF/airdrop-S918WVLU8GZIF-2.tar.gz) as `inputs/archives/airdrop-S918WVLU8GZIF-2.tar.gz`. Run these commands from the repository root.

```sh
bash scripts/sources.sh --release
bash tools/kernel.sh
python3 scripts/package_ksu.py --release
```

The [packager](scripts/package_release.py) checks the firmware hashes and kernel ABI before writing the ZIP and checksum to `dist/`. These offline checks cannot establish whether a transfer will succeed.

For a new release, increase `version` and `versionCode` in [module.prop](module/module.prop), update [CHANGELOG.md](CHANGELOG.md) and push the matching `vX.Y.Z` tag. The workflow verifies the previous release ZIP, carries forward its recognized runtime hashes and tests the upgrade. It publishes `update.json` and the changelog alongside the ZIP. To reproduce those upgrade checks locally, pass `--previous <verified-release.zip>` to the packager and run `python3 tests/test_updates.py <previous.zip> <new.zip>`.

### Earlier experiments

- [v0.3.1 runtime design](variants/runtime/README.md) covers the temporary firmware switch, permissions and cleanup. In the installed test, Wonder stayed up for 17.63 seconds and transmitted traffic, but received none. The OnePlus scheduler logged an RTNL warning during startup.
- [v0.2.4 discovery failures](docs/THREAD_LOG.md#offline-review-of-the-discovery-crashes) document the firmware crashes with the earlier driver and stock firmware.
- [Cold-boot investigation](variants/ezjb/BOOT_SEQUENCE.md) explains why the module switches Wi-Fi after boot.
