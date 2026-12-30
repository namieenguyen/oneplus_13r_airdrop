#!/system/bin/sh
umask 077
. /data/adb/modules/kiwi_mosey_13r/target.sh
exec > "$M/boot.log" 2>&1
target || { echo "Target mismatch. Disable module before an OTA."; exit 1; }
[ ! -e "$M/disable" ] && [ ! -e "$M/remove" ] || exit 1
mkdir -p "$R" && chmod 0700 "$R" || exit 1
if [ "$R/app_v2.xml" -ef "$FILTER" ]; then echo "Filter already mounted"; exit 0; fi
[ "$(digest "$APK")" = 8ddb871f9a4df13181de71a89dcbec9f05ff7a2c9c0519f88e5851e6e7765d14 ] &&
edit_filter "$FILTER" "$R/app_v2.xml" || { echo "Unexpected APK or package filter"; exit 1; }
/system/bin/chcon u:object_r:mosey_server_exec:s0 "$M/server/mosey_server" ||
    { echo "Mosey server policy unavailable"; exit 1; }
chmod 0644 "$R/app_v2.xml" &&
/system/bin/chcon u:object_r:system_file:s0 "$R/app_v2.xml" &&
mount -o bind "$R/app_v2.xml" "$FILTER" || { echo "Cannot bind filter"; exit 1; }
if ! mount -o remount,bind,ro,nosuid,nodev,noexec "$FILTER" ||
   [ "$(digest "$FILTER")" != "$EDIT" ]; then
    umount "$FILTER"
    echo "Cannot verify read-only filter"
    exit 1
fi
echo "Mosey enabled in the systemless package filter. Stock Wi-Fi untouched."
