#!/system/bin/sh
# Executed by BusyBox unshare in a private mount namespace.
. /data/adb/modules/kiwi_mosey_13r/target.sh
. "$M/mosey.sh"
setup_server_view || exit 1
exec "$M/bin/mosey_launch"
