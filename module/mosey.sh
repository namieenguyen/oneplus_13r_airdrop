# Service lifecycle. All PID records and the arm timer live on /dev (tmpfs).
declared() {
    "$M/bin/service_declaration_probe" | grep -Fq "\"name\":\"$SVC\",\"declared\":true"
}
registered() { /system/bin/service check "$SVC" | grep -q ': found$'; }
refresh_manifest() {
    local apex=/apex/apex-info-list.xml copy=$R/apex-copy rc=1
    declared && return 0
    # Some boots cache VINTF before the metamodule mounts system_ext.
    # Temporarily present the same bytes with a different mtime, then unbind.
    [ -s "$apex" ] && [ ! "$apex" -ef "$copy" ] || return 1
    cp "$apex" "$copy" && chmod "$(stat -c %a "$apex")" "$copy" &&
    chown "$(stat -c %u:%g "$apex")" "$copy" &&
    /system/bin/chcon u:object_r:apex_info_file:s0 "$copy" &&
    cmp -s "$apex" "$copy" && [ "$(stat -c %Y "$apex")" != "$(stat -c %Y "$copy")" ] &&
    mount -o bind "$copy" "$apex" || return 1
    if mount -o remount,bind,ro,nosuid,nodev,noexec "$apex" && declared; then rc=0; fi
    [ "$apex" -ef "$copy" ] && umount "$apex" || return 1
    [ "$rc" = 0 ] && declared
}
package_ready() {
    local data perm line
    /system/bin/pm path --user 0 "$PKG" | grep -Fxq "package:$APK" || return 1
    data=$(/system/bin/dumpsys package "$PKG")
    printf '%s\n' "$data" | grep -Eq 'private(Pkg)?Flags=.*PRIVILEGED' || return 1
    printf '%s\n' "$data" | grep -Eq 'User 0:.*installed=true.*enabled=(0|1)( |$)' || return 1
    printf '%s\n' "$data" | grep -Fq 'android.permission.MANAGE_WIFI_INTERFACES: granted=true' || return 1
    NEED=
    COARSE=$(printf '%s\n' "$data" | awk '
        /^    User [0-9]+:/ {owner=($2=="0:")}
        owner && $1=="android.permission.ACCESS_COARSE_LOCATION:" && $2 ~ /^granted=true/ {print "yes"; exit}')
    for perm in NETWORK_FACTORY NEARBY_WIFI_DEVICES BLUETOOTH_SCAN BLUETOOTH_ADVERTISE; do
        printf '%s\n' "$data" | grep -Fxq "      android.permission.$perm" || return 1
        line=$(printf '%s\n' "$data" | awk -v name="android.permission.$perm:" '
            /^    install permissions:/ {active=1}
            /^    User [0-9]+:/ {owner=($2=="0:"); active=0}
            /^      runtime permissions:/ {active=owner}
            active && $1==name {print; exit}')
        case "$line" in
            *granted=true*) continue ;;
            *USER_SET*|*USER_FIXED*|*POLICY_FIXED*|*SYSTEM_FIXED*)
                say "Respecting existing denial for $perm. Check Android app permissions."; return 1 ;;
        esac
        NEED="${NEED:+$NEED }$perm"
    done
}
request_permissions() {
    local requested=$NEED perm result
    for perm in $requested; do
        case "$perm" in NETWORK_FACTORY|NEARBY_WIFI_DEVICES|BLUETOOTH_SCAN|BLUETOOTH_ADVERTISE) ;; *) return 1;; esac
        package_ready || return 1
        case " $NEED " in *" $perm "*) ;; *) continue ;; esac
        result=$(/system/bin/pm grant --user 0 "$PKG" "android.permission.$perm" 2>&1)
        package_ready || return 1
        case " $NEED " in
            *" $perm "*)
                say "Android did not grant $perm. No driver changes."
                [ -z "$result" ] || say "$(printf '%s' "$result" | head -c 200)"
                return 1 ;;
        esac
        say "Granted $perm to stock Mosey for owner"
    done
    [ -z "$NEED" ] || return 1
    say "Permissions verified. Wi-Fi untouched."
}
check_userspace() {
    [ "$(digest "$FILTER")" = "$EDIT" ] && [ "$R/app_v2.xml" -ef "$FILTER" ] ||
        { say "Filter not active. See boot.log."; return 1; }
    for file in "$LIB" "$VINTF"; do
        cmp -s "$M/system$file" "$file" || { say "Missing or conflicting overlay $file"; return 1; }
    done
    server_label "$M/server/mosey_server" ||
        { say "Private Mosey file has the wrong label. Check boot.log."; return 1; }
    package_ready || { say "Stock privileged Mosey app not ready for owner"; return 1; }
    refresh_manifest || { say "Mosey AIDL declaration unavailable"; return 1; }
    if registered || pidof mosey_server >/dev/null; then say "Existing server found"; return 1; fi
}
server_label() {
    [ -f "$1" ] && [ ! -L "$1" ] && [ -x "$1" ] &&
    [ "$(/system/bin/ls -Zd "$1" | awk '{print $1}')" = u:object_r:mosey_server_exec:s0 ]
}
setup_server_view() {
    # Called only in the unshared child. The app and Android keep their normal bin directory.
    local dest=${SERVER%/*} ns
    ns=$(readlink /proc/self/ns/mnt) || return 1
    [ -n "$ns" ] && [ "$ns" != "$(readlink /proc/1/ns/mnt)" ] &&
    awk '/ shared:[0-9]+ / {exit 1}' /proc/self/mountinfo ||
        { echo "Mount namespace is not private"; return 1; }
    "$BB" mount -o bind "$M/server" "$dest" &&
    "$BB" mount -o remount,bind,ro,nosuid,nodev "$dest" ||
        { echo "Server-only bind failed"; return 1; }
    [ "$SERVER" -ef "$M/server/mosey_server" ] && server_label "$SERVER" ||
        { echo "Private executable identity or label mismatch"; return 1; }
}
birth() { awk '{print $22}' "/proc/$1/stat" 2>/dev/null; }
owned() {
    [ -s "$R/pid" ] && read -r pid stamp < "$R/pid" || return 1
    case "$pid:$stamp" in *[!0-9:]*|:*|*:) return 1;; esac
    [ "$pid" -gt 1 ] && [ "$(birth "$pid")" = "$stamp" ] &&
        { [ "/proc/$pid/exe" -ef "$M/server/mosey_server" ] || [ "/proc/$pid/exe" -ef "$M/bin/mosey_launch" ]; }
}
healthy() {
    local failure
    START_ERROR="Mosey PID record missing or invalid"
    [ -s "$R/pid" ] && read -r pid stamp < "$R/pid" || return 1
    case "$pid:$stamp" in *[!0-9:]*|:*|*:) return 1;; esac
    START_ERROR="Mosey exited or PID changed"
    [ "$pid" -gt 1 ] && [ "$(birth "$pid")" = "$stamp" ] || return 1
    START_ERROR="Mosey executable identity mismatch"
    [ "/proc/$pid/exe" -ef "$M/server/mosey_server" ] || return 1
    START_ERROR="Mosey SELinux domain mismatch"
    [ "$(tr -d '\000' < "/proc/$pid/attr/current")" = u:r:mosey_server:s0 ] || return 1
    failure=$(awk '
      /^(Uid|Gid):/ {ids++; for(i=2;i<=5;i++) if($i!=1000) bad=1}
      /^Groups:/ {if(NF==2 && $2==3003) inet=1}
      /^Cap(Inh|Prm|Eff|Bnd|Amb):/ {if($2=="0000000000003000") caps++}
      END {
        if (bad || ids!=2) print "UID or GID"
        else if (!inet) print "supplementary group"
        else if (caps!=5) print "capabilities"
      }' "/proc/$pid/status") || failure="process status"
    if [ -n "$failure" ]; then START_ERROR="Mosey $failure mismatch"; return 1; fi
    START_ERROR="Mosey identity verified but Binder service not found"
    registered || return 1
    START_ERROR=
}
launch_server() {
    local p start rc
    : > "$R/launch.log" || return 1
    /system/bin/chcon u:object_r:kiwi_mosey_log:s0 "$R/launch.log" ||
        { say "Cannot label the private launch log"; return 1; }
    setsid "$BB" unshare -m --propagation private "$BB" sh "$M/launch.sh" 9>&- </dev/null >>"$R/launch.log" 2>&1 &
    p=$!
    start=$(birth "$p")
    if [ -z "$start" ]; then
        say "Mosey launcher PID $p exited early or could not be identified"
        return 1
    fi
    printf '%s %s\n' "$p" "$start" > "$R/pid" ||
        { kill -TERM "$p" 2>/dev/null; return 1; }
    if ! wait_for 8 healthy; then
        if [ ! -d "/proc/$p" ]; then
            wait "$p"
            rc=$?
            say "Mosey exited during startup (PID $p, status $rc)"
        else
            say "$START_ERROR (PID $p)"
        fi
        [ ! -s "$R/launch.log" ] || say "Startup output available in $R/launch.log"
        return 1
    fi
    say "Mosey registered under UID 1000 with only NET_ADMIN and NET_RAW"
}
server_gone() { ! owned && ! registered && ! pidof mosey_server >/dev/null; }
stop_server() {
    if owned; then
        kill -TERM "$pid" || return 1
    fi
    wait_for 5 server_gone || return 1
    rm -f "$R/pid"
}
provider_up() {
    local report p
    SEND_STATE=unknown
    # A ServiceRecord can survive a rejected start. Require a reply from
    # the owner service and match its PID to the stock app process.
    report=$(/system/bin/dumpsys -t 3 activity service "$COMP" 2>/dev/null | awk -v comp="$COMP" '
        $1=="SERVICE" {
            active=($2==comp && $4~/^pid=[1-9][0-9]*$/ && $5=="user=0")
            if (active) pid=substr($4,5)
            client=send=0
        }
        active && $1=="ExternalSharingService" && $2=="state:" {client=1; live=pid}
        client && $2=="SendProvider" {send=1; next}
        send && $1=="State:" {if ($2=="IDLE") idle=1; send=0}
        END {if (live) print live, (idle?"idle":"unknown")}')
    [ -n "$report" ] || return 1
    p=${report%% *}
    [ -r "/proc/$p/cmdline" ] &&
        [ "$(tr '\000' '\n' < "/proc/$p/cmdline" | head -n 1)" = "$PKG" ] || return 1
    SEND_STATE=${report#* }
}
allow_provider() {
    /system/bin/cmd deviceidle tempwhitelist -u 0 -d 120000 "$PKG" </dev/null
}
start_provider() {
    local result rc
    allow_provider || { say "Android denied temporary Mosey startup access."; return 1; }
    if ! provider_up; then
        touch "$R/provider" || return 1
        result=$(/system/bin/am startservice --user 0 -n "$COMP" </dev/null 2>&1)
        rc=$?
        if [ "$rc" != 0 ] || printf '%s\n' "$result" | grep -q '^Error:'; then
            say "Mosey provider start failed. $(printf '%s\n' "$result" | tail -n 1 | head -c 200)"
            return 1
        fi
        wait_for 5 provider_up || { say "No reply from the owner’s Mosey provider."; return 1; }
    fi
    healthy || return 1
    start_renewal
}
start_renewal() {
    rm -f "$R/renew" || return 1
    setsid "$BB" sh "$M/renew.sh" "$pid" "$stamp" 9>&- </dev/null >/dev/null 2>&1 &
    wait_for 3 test -s "$R/renew" || { say "Mosey session timer failed to start."; return 1; }
}
renew_provider() {
    [ -f "$R/session" ] && [ -s "$R/renew" ] && healthy &&
        [ "$pid $stamp" = "$1 $2" ] && provider_up || return 1
    allow_provider || {
        echo "$(date '+%F %T') Android denied Mosey session renewal." >> "$M/action.log"
        return 1
    }
}
stop_provider() {
    rm -f "$R/renew"
    if [ -f "$R/provider" ]; then
        /system/bin/am stopservice --user 0 -n "$COMP" | cat
        rm -f "$R/provider"
    fi
}
