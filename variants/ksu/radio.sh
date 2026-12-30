# Do not force-delete modules or replace anything in vendor_dlkm.
loaded() { [ -d "/sys/module/$1" ]; }
module_is() {
    local d=/sys/module/$1
    [ "$(cat "$d/initstate" 2>/dev/null)" = live ] &&
    [ "$(od -An -tx1 -j16 "$d/notes/.note.gnu.build-id" 2>/dev/null | tr -d ' \n')" = "$2" ]
}
idle_module() { [ "$(cat "/sys/module/$1/refcnt" 2>/dev/null)" = 0 ]; }
# Never probe netlink to decide whether recovery is safe. It can block on
# the same network lock as notifier removal after a firmware failure.
radio_safe() {
    [ ! -e "$R/reboot" ] || return 1
    if ! loaded "$DRIVER"; then ! loaded wonder; return $?; fi
    if module_is "$DRIVER" "$STOCK_ID"; then return 0; fi
    module_is "$DRIVER" "$PORT_ID" &&
        [ "$(cat "/sys/module/$DRIVER/parameters/kiwi_wonder_fault" 2>/dev/null)" = N ]
}
wifi_is() { radio_safe && /system/bin/cmd wifi status | grep -Eiq "^Wi-?Fi is $1"; }
set_wifi() {
    radio_safe || return 1
    /system/bin/cmd wifi set-wifi-enabled "$1" | cat
    wait_for 20 wifi_is "$1" || return 1
    if [ "$1" = disabled ]; then sleep 3; fi
}
radio_free() {
    local devs
    radio_safe || return 1
    devs=$(/system/bin/iw dev) || return 1
    if [ "$1" != recovery ]; then
        wlan_exists && printf '%s\n' "$devs" | grep -Eq '^[[:space:]]*Interface wlan0$' || return 1
    fi
    ! printf '%s\n' "$devs" | grep -Eq '^[[:space:]]*type (AP|P2P-GO|P2P-client|monitor|mesh|IBSS)' &&
    [ ! -e /sys/class/net/wondertap0 ] && [ ! -e /sys/class/net/wonder0 ]
}
stock_ready() {
    [ "$(cat /proc/sys/kernel/modules_disabled)" = 0 ] &&
    module_is "$DRIVER" "$STOCK_ID" && idle_module "$DRIVER" && ! loaded wonder &&
    [ ! -e /sys/bus/platform/devices/kiwi-wondertap ] &&
    [ ! -e /sys/class/ieee80211/wonder ] || return 1
    for dep in cfg80211 mac80211 cnss_utils cnss_nl ipam cnss_prealloc qcom_iommu_util sched_walt qcom_va_minidump cnss2; do
        loaded "$dep" || return 1
    done
    wifi_is enabled && radio_free
}
bound() {
    radio_safe &&
    [ -e /sys/bus/platform/drivers/kiwi-wondertap/kiwi-wondertap ] &&
    [ -d /sys/class/ieee80211/wonder ] &&
    /system/bin/iw phy wonder info >/dev/null
}
insert() { /system/bin/insmod "$@"; }
remove_known() {
    module_is "$1" "$2" && idle_module "$1" && radio_safe &&
        /system/bin/rmmod "$1" && ! loaded "$1"
}
wlan_exists() { [ -e /sys/class/net/wlan0 ]; }
link_up() { radio_safe && /system/bin/iw dev wlan0 link 2>/dev/null | grep -q '^Connected to '; }
link_frequency() {
    radio_safe || return 1
    /system/bin/iw dev wlan0 link 2>/dev/null | awk '$1=="freq:" {print $2; exit}'
}
scan_once() { radio_safe && /system/bin/cmd wifi start-scan >/dev/null 2>&1; }
wait_for_link() {
    [ -f "$R/had_link" ] || return 0
    wait_for 12 link_up && return 0
    radio_safe || return 1
    scan_once
    wait_for 13 link_up
}
start_radio() {
    local freq=
    stock_ready && healthy || return 1
    touch "$R/radio" || return 1
    rm -f "$R/had_link" || return 1
    if link_up; then
        touch "$R/had_link" || return 1
        freq=$(link_frequency)
    fi
    say "Disabling Wi-Fi for the temporary swap"
    set_wifi disabled && ! loaded wonder && remove_known "$DRIVER" "$STOCK_ID" || return 1
    say "Loading the OnePlus KIWI port"
    case "$freq" in
        5[0-8][0-9][0-9])
            say "Requesting one passive rejoin scan at $freq MHz"
            insert "$M/kernel/$DRIVER.ko" "kiwi_rejoin_mhz=$freq" || return 1 ;;
        *) insert "$M/kernel/$DRIVER.ko" || return 1 ;;
    esac
    module_is "$DRIVER" "$PORT_ID" &&
    wait_for 25 wlan_exists && set_wifi enabled || return 1
    wait_for_link || { say "Wi-Fi did not reconnect after the driver swap."; return 1; }
    radio_safe && healthy || return 1
    say "Loading Wonder and checking platform binding"
    ! loaded wonder && touch "$R/wonder" && insert "$M/kernel/wonder.ko" &&
    module_is wonder "$WONDER_ID" && wait_for 12 bound || return 1
    if [ -f "$R/had_link" ] && ! link_up; then
        say "Wi-Fi link dropped while loading Wonder."
        return 1
    fi
    healthy && bound
}
restore_radio() {
    radio_safe || return 1
    [ -e "$R/radio" ] || return 0
    if ! module_is "$DRIVER" "$STOCK_ID"; then
        if loaded "$DRIVER"; then
            module_is "$DRIVER" "$PORT_ID" && radio_free recovery || return 1
            wifi_is disabled || set_wifi disabled || return 1
        fi
        if loaded wonder; then
            [ -e "$R/wonder" ] && remove_known wonder "$WONDER_ID" || return 1
        fi
        if loaded "$DRIVER"; then remove_known "$DRIVER" "$PORT_ID" || return 1; fi
        stock_files && insert "$STOCK" && module_is "$DRIVER" "$STOCK_ID" || return 1
        # Allow OxygenOS to register the restored interface before enabling it.
        wait_for 12 wlan_exists || return 1
        sleep 2
    fi
    if ! wifi_is enabled && ! set_wifi enabled; then
        module_is "$DRIVER" "$STOCK_ID" && wlan_exists && set_wifi enabled || return 1
    fi
    wait_for 25 wlan_exists && ! loaded wonder && module_is "$DRIVER" "$STOCK_ID" || return 1
    if wait_for_link; then
        say "Stock Wi-Fi restored"
    else
        say "Stock driver restored. Wi-Fi is on but has not reconnected."
    fi
    rm -f "$R/wonder" "$R/radio" "$R/had_link"
}
