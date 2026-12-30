# Appended to the pinned diagnostic after it takes the lock and sets its restore trap.
sharing_off() {
    ! pidof mosey_server >/dev/null && ! pidof "$PKG" >/dev/null &&
    [ "$(/system/bin/service check "$SVC")" = "Service $SVC: not found" ] &&
    [ ! -e /sys/class/net/wondertap0 ] && [ ! -e /sys/class/net/wonder0 ]
}
# start_radio calls healthy immediately before inserting Wonder as well.
healthy() { radio_safe && sharing_off; }
idle_sample() {
    local freq
    healthy && module_is "$DRIVER" "$PORT_ID" && module_is wonder "$WONDER_ID" &&
    idle_module wonder && bound && link_up || return 1
    freq=$(link_frequency)
    case "$freq" in ''|*[!0-9]*) return 1 ;; esac
    say "uptime=$(cut -d' ' -f1 /proc/uptime) Wonder bound, idle, fault=N, wlan0 connected at $freq MHz"
}
healthy && link_up && [ ! -e "$R/wonder" ] || exit 1
start_radio && donor_pair || exit 1
sample=0
while :; do
    idle_sample || { say "Wonder idle check failed at sample $sample"; exit 1; }
    [ "$sample" -lt 12 ] || break
    sleep 10 || exit 1
    sample=$((sample+1))
done
donor_pair && healthy || exit 1
say "Wonder idle checks passed. Restoring stock."
