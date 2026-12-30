# Read-only snapshot. Use fixed fields and never return SSIDs, addresses or process data.
snapshot() {
    local state=off wifi=unknown driver=unknown wonder=0 server=0 provider=0 session=0
    local permits=unknown link busy=0 SEND_STATE=unknown
    if [ -f "$R/action.lock" ]; then
        (flock -n 8) 8<"$R/action.lock" || busy=1
    fi
    [ ! -e "$R/session" ] || session=1
    if module_is "$DRIVER" "$STOCK_ID"; then driver=stock
    elif module_is "$DRIVER" "$PORT_ID"; then driver=port; fi
    if { [ "$busy" = 0 ] && [ -e "$R/transition" ]; } || ! radio_safe; then
        printf 'state=reboot\nwifi=unknown\ndriver=%s\nwonder=unknown\nserver=unknown\nprovider=unknown\npermissions=unknown\nsender=unknown\n' "$driver"
        grep '^version=' "$M/module.prop"
        return
    fi
    module_is wonder "$WONDER_ID" && bound && wonder=1
    healthy && server=1
    provider_up && provider=1
    if wifi_is enabled; then
        wifi=enabled
        link=$(radio_safe && /system/bin/iw dev wlan0 link 2>/dev/null)
        case "$link" in
            Connected*)
                wifi=connected
                printf '%s\n' "$link" | awk '$1=="freq:" {print "freq=" int($2)} $1=="signal:" {print "rssi=" int($2)}'
                ;;
        esac
    elif wifi_is disabled; then wifi=disabled; fi
    if package_ready >/dev/null 2>&1; then permits=$(permission_mask); fi
    if [ "$busy" = 1 ]; then state=busy
    elif ! target || [ ! -d "$R" ]; then state=blocked
    elif [ "$session" = 1 ]; then
        if [ -f "$R/had_link" ] && [ "$wifi" != connected ]; then state=recovery
        elif [ "$driver:$wonder:$server:$provider" = port:1:1:1 ] && [ "$wifi" != disabled ]; then state=on
        else state=recovery; fi
    elif [ "$driver" != stock ] || loaded wonder || [ -e "$R/radio" ]; then state=conflict
    elif [ -e "$M/disable" ] || [ -e "$M/remove" ] || [ "$(prop sys.user.0.ce_available)" != true ] ||
         [ "$permits" = unknown ] || [ ! "$R/app_v2.xml" -ef "$FILTER" ]; then state=blocked
    elif [ "$COARSE" != yes ]; then state=location
    elif [ "$permits" != 0 ]; then state=permissions
    fi
    printf 'state=%s\nwifi=%s\ndriver=%s\nwonder=%s\nserver=%s\nprovider=%s\npermissions=%s\n' \
        "$state" "$wifi" "$driver" "$wonder" "$server" "$provider" "$permits"
    printf 'sender=%s\n' "$SEND_STATE"
    grep '^version=' "$M/module.prop"
}
