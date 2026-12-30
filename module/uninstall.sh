#!/system/bin/sh
# Android and the module manager remove the mounts and policy at reboot.
# Never unload a running radio during a KernelSU boot/uninstall hook.
echo "Reboot to drop the temporary driver, service, SELinux rules and mounts."
