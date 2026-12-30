#!/system/bin/sh
# One temporary discovery session from the checked idle bundle, never installed.
# The only payload Quick Share may display is the plain blue test JPEG.
umask 077
T=$(pwd -P) || exit 1
case "$T" in /dev/kiwi-trial.??????) ;; *) exit 1 ;; esac
verify_manifest() {
    (cd "$1" && echo "$2  runtime.sha256" | sha256sum -c - >/dev/null &&
        sha256sum -c runtime.sha256 >/dev/null)
}
verify_manifest "$T" d0a47f0020692e58bacdde49b1ea2111d228689ae891bb4955de2b62d1ddc725 || exit 1
. ./target.sh || exit 1
INST=$M
verify_manifest "$INST" 698bc722b96fddc9c1389d7c491e73866974b4a9545aa0e637bd90913da0df71 || exit 1
M=$T
. ./radio.sh || exit 1
M=$INST
. "$INST/mosey.sh" || exit 1
. "$T/cleanup.sh" || exit 1
# The installed timer sources v0.2.4's old driver IDs. A single 15-sample
# test fits within start_provider's original 120 s exemption. No renewal.
start_renewal() { radio_safe && healthy && provider_up; }
say() { echo "$*"; }
wait_for() {
    local n=$1
    shift
    while ! "$@"; do
        [ "$n" -gt 0 ] && radio_safe || return 1
        sleep 1
        n=$((n-1))
    done
}
require_reboot() {
    touch "$R/reboot"
    rm -f "$R/renew"
    say "Unsafe to change radio. Reboot required."
    return 1
}
# Only the radio code reads the temporary archive. Keep the server identity
# check pointed at the verified installed executable in its private namespace.
start_trial() (
    M=$T
    healthy() ( M=$INST; . "$INST/mosey.sh" && healthy; )
    # Lab only. This boot repeatedly exhausted order-5 pages between the
    # driver swap and ieee80211_txq_setup_flows. Compact just before probe.
    insert() {
        if [ "$1" = "$M/kernel/wonder.ko" ]; then
            radio_safe && echo 1 > /proc/sys/vm/compact_memory || return 1
            radio_safe || return 1
        fi
        /system/bin/insmod "$@"
    }
    start_radio
)
share=com.google.android.gms/.nearby.sharing.main.MainActivity
foreground() {
    /system/bin/dumpsys -t 2 activity activities |
        grep -E 'topResumedActivity|mResumedActivity' | grep -F "$share" >/dev/null
}
unlocked() {
    /system/bin/dumpsys -t 2 trust | grep -m1 'deviceLocked=' | grep -q 'deviceLocked=0' &&
    /system/bin/dumpsys -t 2 power | grep 'mWakefulness=Awake' >/dev/null
}
dismiss() {
    [ "$opened" = yes ] || return 0
    if foreground; then /system/bin/input keyevent KEYCODE_BACK; sleep 1; fi
    ! foreground
}
finish() {
    trap - EXIT HUP INT TERM
    dismiss || { say "Quick Share still open. Session retained."; exit 1; }
    radio_safe && [ ! -e "$R/transition" ] || { require_reboot; exit 1; }
    if [ "$opened" = yes ]; then
        wait_for 12 sharing_stopped || {
            if radio_safe; then say "Sender busy. Session retained."; else require_reboot; fi
            exit 1
        }
        say "Discovery stopped, checking stock restoration"
    fi
    stop_sharing || exit 1
    ( M=$T; restore_radio ) && rm -f "$R/session" ||
        { require_reboot; exit 1; }
}
sample() {
    local state net=absent tun=absent fd
    radio_safe && module_is "$DRIVER" "$PORT_ID" && module_is wonder "$WONDER_ID" || return 1
    state=$(/system/bin/dumpsys -t 2 activity service "$COMP" | awk '
        $2=="SendProvider" {send=1; next}
        send && $1=="State:" {if ($2=="IDLE" || $2=="DISCOVERING") print $2; send=0}')
    if [ -e /sys/class/net/wondertap0 ] || [ -e /sys/class/net/wonder0 ]; then net=present; fi
    radio_safe || return 1
    owned || return 1
    for fd in /proc/"$pid"/fd/*; do
        if [ "$fd" -ef /dev/tun ]; then tun=open; break; fi
    done
    say "uptime=$(cut -d' ' -f1 /proc/uptime) sender=${state:-unknown} netdev=$net tun=$tun fault=N"
    if [ "$state" = DISCOVERING ]; then seen=yes; fi
}
exec 9>>"$R/action.lock" || exit 1
flock -n 9 && target && [ "$(prop sys.boot_completed)" = 1 ] &&
[ "$(prop sys.user.0.ce_available)" = true ] && [ "$(/system/bin/am get-current-user)" = 0 ] &&
[ ! -e "$M/disable" ] && [ ! -e "$M/remove" ] || exit 1
for mark in session transition reboot donor firmware radio wonder pid provider renew; do
    [ ! -e "$R/$mark" ] || exit 1
done
stock_ready && stock_pair && platform_ok && link_up && ! foreground &&
! provider_up && ! registered && ! pidof mosey_server >/dev/null &&
package_ready && [ -z "$NEED" ] || exit 1
say "Radio, permissions and installed service files verified"
[ "$1" != preflight ] || exit 0
[ "$1" = discover ] && [ -n "$2" ] || exit 2
case "$2" in *[!0-9]*) exit 2 ;; esac
uri=content://media/external/images/media/$2
[ "$(/system/bin/content read --uri "$uri" | sha256sum | cut -d' ' -f1)" = cfd275fe7d494c8591d1d5e4b0f2c2cc9cb917049aaa99b5c4c93aacc12f4526 ] ||
    { say "Test JPEG mismatch"; exit 1; }
unlocked && [ "$(/system/bin/settings get global bluetooth_on)" = 1 ] &&
check_userspace && [ -z "$NEED" ] || { say "Check unlock, Bluetooth and service readiness"; exit 1; }
opened=no
seen=no
touch "$R/session" || exit 1
trap finish EXIT
trap 'exit 1' HUP INT TERM
launch_server && start_trial && radio_safe && donor_pair && start_provider &&
healthy && provider_up && [ "$SEND_STATE" = idle ] && bound && link_up && unlocked || exit 1
touch "$R/provider_ready" || exit 1
say "Ready at $(link_frequency) MHz. Opening Quick Share once."
radio_safe || exit 1
opened=yes
/system/bin/am start --user 0 -n "$share" -a android.intent.action.SEND -t image/jpeg \
    --grant-read-uri-permission --eu android.intent.extra.STREAM "$uri" >/dev/null || exit 1
n=0
while [ "$n" -lt 15 ]; do
    sleep 1
    sample || { say "Radio or module check failed"; exit 1; }
    n=$((n+1))
done
[ "$seen" = yes ] && radio_safe && healthy
