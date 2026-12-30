#!/system/bin/sh
# Manual laboratory checks only. Never called by boot, Action or WebUI.
umask 077
. /data/adb/modules/kiwi_mosey_13r/target.sh
. "$M/radio.sh"
say() { echo "$*"; }
require_reboot() { touch "$R/reboot"; say "Stop and reboot to restore stock Wi-Fi."; return 1; }
wait_for() {
    local n=$1
    shift
    while ! "$@"; do
        [ "$n" -gt 0 ] && radio_safe || return 1
        sleep 1
        n=$((n-1))
    done
}
# No native server or sharing provider during this test.
healthy() { radio_safe; }
case "$1" in check-stock|wifi-round-trip) ;; *) exit 2 ;; esac
[ -d "$R" ] && [ ! -e "$M/disable" ] && [ ! -e "$M/remove" ] || exit 1
exec 9>"$R/action.lock" || exit 1
flock -n 9 && target && [ "$(prop sys.boot_completed)" = 1 ] &&
[ "$(prop sys.user.0.ce_available)" = true ] && [ ! -e "$R/session" ] &&
[ ! -e "$R/transition" ] && [ ! -e "$R/radio" ] &&
(cd "$M" && sha256sum -c runtime.sha256 >/dev/null) &&
stock_ready && stock_pair && platform_ok || exit 1
if [ "$1" = check-stock ]; then
    cache_step 0
    exit $?
fi
finish_test() {
    trap - EXIT HUP INT TERM
    if restore_radio; then rm -f "$R/session"; else require_reboot; exit 1; fi
}
touch "$R/session" || exit 1
trap finish_test EXIT
trap 'exit 1' HUP INT TERM
start_radio wifi-only || exit 1
say "Samsung Wi-Fi verified without Wonder. Restoring stock."
