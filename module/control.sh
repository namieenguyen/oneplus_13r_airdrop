#!/system/bin/sh
umask 077
. /data/adb/modules/kiwi_mosey_13r/target.sh
. "$M/mosey.sh"
. "$M/radio.sh"
say() {
    printf '%s\n' "$*"
    printf '%s %s\n' "$(date '+%F %T')" "$*" >> "$M/action.log"
}
wait_for() {
    local n=$1
    shift
    while ! "$@"; do
        [ "$n" -gt 0 ] && radio_safe || return 1
        sleep 1
        n=$((n-1))
    done
}
uptime_s() { cut -d. -f1 /proc/uptime; }
armed() {
    local now until
    [ -f "$1" ] && read -r until < "$1" || return 1
    case "$until" in ''|*[!0-9]*) return 1;; esac
    now=$(uptime_s)
    [ "$now" -lt "$until" ] && [ "$until" -le $((now+60)) ]
}
require_reboot() {
    touch "$R/reboot"
    rm -f "$R/renew"
    say "Reboot to restore stock Wi-Fi. Live driver changes are unsafe after a radio or recovery failure."
    return 1
}
. "$M/cleanup.sh" || exit 1
cleanup() {
    trap - EXIT HUP INT TERM
    radio_safe || { require_reboot; return 1; }
    stop_sharing || return 1
    if radio_safe && restore_radio; then
        rm -f "$R/session"
        return 0
    fi
    require_reboot
}
preflight() {
    [ ! -e "$M/disable" ] && [ ! -e "$M/remove" ] &&
    [ "$(prop sys.boot_completed)" = 1 ] && [ "$(prop sys.user.0.ce_available)" = true ] &&
    [ "$(/system/bin/am get-current-user)" = 0 ] ||
        { say "Enable the module, reboot and unlock as owner"; return 1; }
    (cd "$M" && sha256sum -c runtime.sha256 >/dev/null) && stock_files ||
        { say "Payload or stock file mismatch"; return 1; }
    stock_ready || { say "Stock Wi-Fi must be enabled and idle. Turn off hotspot and Wi-Fi Direct."; return 1; }
    check_userspace || return 1
    [ "$COARSE" = yes ] || {
        say "Mosey needs approximate location for the Wi-Fi country code. Check Android app permissions."
        return 1
    }
}
permission_mask() {
    local mask=0 perm
    for perm in $NEED; do
        case "$perm" in
            NETWORK_FACTORY) mask=$((mask | 1)) ;;
            NEARBY_WIFI_DEVICES) mask=$((mask | 2)) ;;
            BLUETOOTH_SCAN) mask=$((mask | 4)) ;;
            BLUETOOTH_ADVERTISE) mask=$((mask | 8)) ;;
            *) return 1 ;;
        esac
    done
    echo "$mask"
}
control() {
    local op=${1:-action}
    case "$op" in action|enable|disable|grant-[1-9]|grant-1[0-5]) ;; *) return 2 ;; esac
    target || { say "Wrong device, build, kernel or SELinux state"; return 1; }
    radio_safe || { require_reboot; return 1; }
    [ ! -e "$R/transition" ] || { require_reboot; return 1; }
    if [ -e "$R/session" ]; then
        case "$op" in
            enable) say "A session already exists. Refresh to see its status."; return 1 ;;
            grant-*) say "End the session before changing permissions."; return 1 ;;
        esac
        say "Stopping the sharing session"
        cleanup
        return $?
    fi
    local confirm=no approved=
    if [ "$op" = disable ]; then say "No session to stop."; return 0; fi
    if [ "$op" = enable ]; then
        confirm=yes
    elif [ "$op" != action ]; then
        approved=web
    elif armed "$R/permissions"; then
        approved=$(sed -n '2p' "$R/permissions")
    elif armed "$R/arm"; then
        confirm=yes
    fi
    rm -f "$R/arm" "$R/permissions" || return 1
    preflight || return 1
    if [ "$approved" = web ]; then
        [ "$op" = "grant-$(permission_mask)" ] ||
            { say "Permission list changed. Refresh before granting."; return 1; }
        request_permissions
        return $?
    fi
    if [ "$op" = enable ] && [ -n "$NEED" ]; then
        say "Permissions required. Review the list in the WebUI."
        return 1
    fi
    if [ -n "$approved" ]; then
        [ "$approved" = "$NEED" ] || { say "Permissions changed. Run preflight again."; return 1; }
        request_permissions
        return $?
    fi
    touch "$R/session" || return 1
    trap 'cleanup' EXIT
    trap 'exit 1' HUP INT TERM
    launch_server || return 1
    if [ "$confirm" != yes ] || [ -n "$NEED" ]; then
        cleanup || return 1
        if [ -n "$NEED" ]; then
            say "Stock Mosey lacks $NEED"
            say "Only if you agree, press Action within 60s to request these Android permissions."
            say "Grants persist across reboots. This step cannot swap Wi-Fi. Let it expire to cancel."
            printf '%s\n%s\n' "$(($(uptime_s)+60))" "$NEED" > "$R/permissions"
            return $?
        fi
        echo "$(($(uptime_s)+60))" > "$R/arm" || return 1
        say "Preflight passed. Stock Wi-Fi is still active."
        say "WARNING: the test can crash the kernel, disconnect Wi-Fi or reboot the device."
        say "Press Action again within 60 seconds ONLY to swap driver and firmware. Otherwise let this expire."
        return 0
    fi
    start_radio || { say "Radio startup failed. Checking whether rollback is safe."; return 1; }
    radio_safe && start_provider && touch "$R/provider_ready" && bound && wifi_is enabled ||
        { say "Provider or radio unavailable. Attempting rollback."; return 1; }
    trap - EXIT HUP INT TERM
    say "Wonder PHY, server and Quick Share provider detected. Transfers remain unverified."
    say "Close Quick Share before turning off AirDrop."
}
case "$1" in
    status) . "$M/status.sh"; say() { :; }; snapshot; exit $? ;;
    logs)
        [ ! -f "$M/boot.log" ] || tail -n 3 "$M/boot.log"
        [ ! -f "$M/action.log" ] || tail -n 35 "$M/action.log"
        exit 0 ;;
esac
[ -d "$R" ] || { echo "Boot hook did not run. Reboot and inspect boot.log."; exit 1; }
exec 9>"$R/action.lock" || exit 1
flock -n 9 || { echo "An Action is in progress"; exit 1; }
control "$@"
