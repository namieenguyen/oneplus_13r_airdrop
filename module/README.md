# Quick Share with AirDrop for the OnePlus 13R

This experimental KernelSU module targets CPH2645 on OxygenOS 16.0.10.500(EX01). It starts with stock Wi-Fi. Turning on AirDrop temporarily switches to the ported driver and firmware. The switch can disconnect Wi-Fi, crash the driver or require a forced restart. Use an independent recovery method and remove the module before an OxygenOS update.

Install the ZIP in KernelSU Manager and reboot. Open the module WebUI to check status or start a session. Close Quick Share before restoring stock Wi-Fi. If the WebUI requests a reboot, restart Android before attempting another session.

The firmware pair comes from the Galaxy S24 Ultra set used by the S23 Ultra AirDrop port. The package includes the OnePlus and Samsung port patches, captured ABI references and sources and licenses for the bundled userspace helpers. The build checks the package and kernel ABI offline. Discovery and file transfers still require hardware verification.
