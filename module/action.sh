#!/system/bin/sh
export ASH_STANDALONE=1
BB=/data/adb/ksu/bin/busybox
exec "$BB" nsenter -t 1 -m -n -- "$BB" sh /data/adb/modules/kiwi_mosey_13r/control.sh
