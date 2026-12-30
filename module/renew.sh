#!/system/bin/sh
# OxygenOS stops idle background services shortly after the exemption expires.
# Renew only for this exact server lifetime. Never start a process or radio here.
umask 077
. /data/adb/modules/kiwi_mosey_13r/target.sh
. "$M/mosey.sh"
. "$M/radio.sh"
[ -f "$R/session" ] && radio_safe && healthy && [ "$pid $stamp" = "$1 $2" ] || exit 1
echo "$1 $2" > "$R/renew" || exit 1
while sleep 60; do
    [ -s "$R/renew" ] || exit 0
    (
        flock -n 9 || exit 0
        radio_safe && renew_provider "$1" "$2"
    ) 9>"$R/action.lock" || exit 0
done
