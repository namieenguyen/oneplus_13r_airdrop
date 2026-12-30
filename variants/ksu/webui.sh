#!/system/bin/sh
# Only explicit operations. Never translate a WebUI request into an Action press.
[ "$#" = 1 ] || exit 2
case "$1" in
    status|logs|enable|disable|grant-[1-9]|grant-1[0-5]) ;;
    *) echo "Unknown operation"; exit 2 ;;
esac
export ASH_STANDALONE=1
BB=/data/adb/ksu/bin/busybox
exec "$BB" nsenter -t 1 -m -n -- "$BB" sh /data/adb/modules/kiwi_mosey_13r/control.sh "$1"
