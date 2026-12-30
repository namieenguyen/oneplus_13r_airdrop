#!/system/bin/sh
# Before PackageManager scans privileged packages. No framework or radio commands.
export ASH_STANDALONE=1
BB=/data/adb/ksu/bin/busybox
exec "$BB" nsenter -t 1 -m -- "$BB" sh /data/adb/modules/kiwi_mosey_13r/boot.sh
