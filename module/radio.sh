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
CACHE_ID=1a65735b313741d30360f20803cc15232423fd2a
. "$M/firmware.sh"
# On-demand only. The controller holds action.lock and the init mount namespace.
# A transition marker means a process died or firmware state is uncertain.
start_radio() {
    local freq=
    stock_ready && healthy && cache_step 0 && mkdir -m 0700 "$RAMFW" || return 1
    prepare_pair || { drop_pair; say "Firmware staging refused. Stock radio untouched."; return 1; }
    touch "$R/radio" && rm -f "$R/had_link" || return 1
    if link_up; then
        touch "$R/had_link" || return 1
        freq=$(link_frequency)
    fi
    say "Disabling Wi-Fi for the temporary driver and firmware swap"
    set_wifi disabled && ! loaded wonder && wifi_is disabled &&
    touch "$R/transition" && remove_known "$DRIVER" "$STOCK_ID" &&
    cache_step 1 && rm "$R/transition" || return 1
    bind_image "$PHY" && bind_image "$FW" && donor_pair && platform_ok || return 1
    # Once insertion begins, failure can leave unknown DMA or firmware state.
    touch "$R/transition" || return 1
    case "$freq" in
        5[0-8][0-9][0-9]) insert "$M/kernel/$DRIVER.ko" "kiwi_rejoin_mhz=$freq" || return 1 ;;
        *) insert "$M/kernel/$DRIVER.ko" || return 1 ;;
    esac
    module_is "$DRIVER" "$PORT_ID" && wait_for 25 wlan_exists &&
    set_wifi enabled && radio_safe && donor_pair && cache_step 2 &&
    touch "$R/donor" && rm "$R/transition" || return 1
    wait_for_link || { say "Wi-Fi did not reconnect after the swap."; return 1; }
    radio_safe && healthy && donor_pair || return 1
    [ "${1:-}" != wifi-only ] || return 0
    say "Verified Samsung firmware and PHY. Loading Wonder."
    ! loaded wonder && touch "$R/wonder" && insert "$M/kernel/wonder.ko" &&
    module_is wonder "$WONDER_ID" && wait_for 12 bound || return 1
    if [ -f "$R/had_link" ] && ! link_up; then return 1; fi
    healthy && bound
}
restore_radio() {
    radio_safe && [ ! -e "$R/transition" ] || return 1
    [ -e "$R/radio" ] || return 0
    if ! module_is "$DRIVER" "$STOCK_ID"; then
        if [ -e "$R/donor" ]; then
            module_is "$DRIVER" "$PORT_ID" && donor_pair &&
            radio_free recovery && cache_step 2 && set_wifi disabled || return 1
            if loaded wonder; then
                [ -e "$R/wonder" ] && remove_known wonder "$WONDER_ID" || return 1
            fi
            wifi_is disabled && touch "$R/transition" && remove_known "$DRIVER" "$PORT_ID" &&
            cache_step 3 && rm "$R/donor" "$R/transition" || return 1
        elif loaded "$DRIVER"; then
            return 1
        fi
        # A failed bind before driver insertion also follows this path.
        unbind_pair && platform_ok && touch "$R/transition" &&
        insert "$STOCK" && module_is "$DRIVER" "$STOCK_ID" &&
        wait_for 12 wlan_exists || return 1
        sleep 2
    fi
    [ ! -e "$R/donor" ] && stock_pair && ! loaded wonder && module_is "$DRIVER" "$STOCK_ID" || return 1
    wifi_is enabled || set_wifi enabled || return 1
    wait_for 25 wlan_exists && cache_step 0 && rm -f "$R/transition" || return 1
    if wait_for_link; then
        say "Stock Wi-Fi driver, firmware and PHY restored"
    else
        say "Verified stock radio. Wi-Fi has not reconnected."
    fi
    drop_pair && rm -f "$R/wonder" "$R/radio" "$R/had_link" "$R/ddr.0" "$R/ddr.2"
}
