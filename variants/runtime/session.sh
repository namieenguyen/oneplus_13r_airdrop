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
