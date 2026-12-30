# Caller holds action.lock. Only the on-demand Samsung session owns these devices.
wonder_interfaces() {
    [ -e /sys/class/net/wonder0 ] || [ -e /sys/class/net/wondertap0 ]
}
wonder_owned() {
    radio_safe && [ ! -e "$R/transition" ] && [ -f "$R/session" ] &&
    [ -f "$R/donor" ] && [ -f "$R/wonder" ] &&
    module_is "$DRIVER" "$PORT_ID" && module_is wonder "$WONDER_ID" &&
    [ /sys/class/net/wonder0/phy80211 -ef /sys/class/ieee80211/wonder ] &&
    [ "$(cat /sys/class/net/wonder0/type)" = 803 ]
}
sharing_idle() {
    local state
    radio_safe && provider_up && [ "$SEND_STATE" = idle ] || return 1
    state=$(/system/bin/dumpsys -t 3 activity service "$COMP") || return 1
    printf '%s\n' "$state" | awk '
        $2=="SendProvider" {send=1; next}
        send && $1=="State:" {senders++; idle=($2=="IDLE"); send=0}
        /Receive provider transferring:/ {receivers++; off=($NF=="false")}
        END {exit !(senders==1 && receivers==1 && idle && off)}'
}
provider_exited() {
    # A stale Android service record has no live sender to report IDLE.
    # Require independent confirmation from Binder and the network devices.
    local report
    radio_safe && ! wonder_interfaces && [ -f "$R/provider" ] &&
    ! pidof "$PKG" >/dev/null && healthy || return 1
    report=$(/system/bin/dumpsys -t 3 activity service "$COMP" 2>/dev/null) || return 1
    printf '%s\n' "$report" | awk -v comp="$COMP" '
        $1=="SERVICE" && $2==comp {count++; dead=($4=="pid=(not" && $5=="running)")}
        END {exit !(count==1 && dead)}' &&
    [ "$(/system/bin/dumpsys -t 3 "$SVC" 2>/dev/null)" = 'Mosey is not running' ] &&
    ! pidof "$PKG" >/dev/null && radio_safe && ! wonder_interfaces
}
sharing_stopped() {
    sharing_idle || provider_exited
}
close_wonder() {
    radio_safe && server_gone || return 1
    wonder_interfaces || return 0
    # Bringing down the mac80211 interface invokes wonder_stop, which
    # destroys the vendor interface. Never operate on wondertap0 directly.
    wonder_owned && idle_module wonder && radio_safe &&
    /system/bin/ip link set dev wonder0 down || return 1
    wait_for 5 test ! -e /sys/class/net/wondertap0 || return 1
    if [ -e /sys/class/net/wonder0 ]; then
        local flags
        wonder_owned && flags=$(cat /sys/class/net/wonder0/flags) || return 1
        case "$flags" in 0x?*) ;; *) return 1 ;; esac
        [ $((flags & 1)) = 0 ] && radio_safe && server_gone &&
        /system/bin/iw dev wonder0 del || return 1
    fi
    radio_safe && ! wonder_interfaces || return 1
    say "Closed idle Wonder interfaces"
}
stop_sharing() {
    radio_safe && [ ! -e "$R/transition" ] || { require_reboot; return 1; }
    if wonder_interfaces || [ -f "$R/provider" ]; then
        # Discovery can be active before the first interface appears.
        if wonder_interfaces && ! wonder_owned; then
            say "Cannot verify ownership of the Wonder interface."
            return 1
        fi
        if wonder_interfaces || [ -f "$R/provider_ready" ] || provider_up; then
            sharing_stopped || { say "Close Quick Share and finish transfers before stopping."; return 1; }
        fi
    fi
    radio_safe || { require_reboot; return 1; }
    stop_provider
    radio_safe && stop_server && close_wonder && rm -f "$R/provider_ready" ||
        { require_reboot; return 1; }
}
