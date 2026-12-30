# KernelSU extracts the ZIP and sources this script.
[ -n "$KSU" ] && [ -x /data/adb/ksu/bin/busybox ] || abort "KernelSU with BusyBox required"
(cd "$MODPATH" && sha256sum -c payload.sha256) || abort "Invalid payload"
. "$MODPATH/target.sh"
target && stock_files || abort "Requires stock CPH2645 .500, matching kernel, driver, firmware and Mosey"
# A live upgrade must leave the current session intact until reboot.
if [ -e "$R/session" ]; then
    [ "$MODPATH" = /data/adb/modules_update/kiwi_mosey_13r ] &&
    [ "$(digest "$FILTER")" = "$EDIT" ] ||
        abort "End the running test and reboot first"
fi
case "$(digest "$FILTER")" in
    "$ORIG")
        for f in "$SERVER" "$LIB" "$VINTF"; do
            [ ! -e "$f" ] || abort "Another Mosey stack exists at $f"
        done ;;
    "$EDIT")
        runtime_hash=$(digest "$M/runtime.sha256")
        case "$runtime_hash" in
            f780b606c2bb64265b7a0d37baba25cb1b3143a63693b095bd55d4609410b8d5)
                old_version=0.1.0
                cmp -s "$SERVER" "$M/system$SERVER" || abort "Conflicting live overlay $SERVER" ;;
            fcf281685b616d53053d1590269319fdae3c6232e52db34309674bf2206a9925)
                old_version=0.1.1
                [ ! -e "$SERVER" ] || abort "Unexpected global Mosey server" ;;
            47f9a6223a06951c91285dc4c6b5645075580e9e13a1aec159b041d1248311ef)
                old_version=0.1.2
                [ ! -e "$SERVER" ] || abort "Unexpected global Mosey server" ;;
            344550d25eafa2eb3d6b56bed7df7167d6895348bad271cb098c6ddbce153b7a)
                old_version=0.1.3
                [ ! -e "$SERVER" ] || abort "Unexpected global Mosey server" ;;
            307a9ba8c9adda49d03dfcae41fca22409ca89c74a64628610a9e4b44617e865)
                old_version=0.2.0
                [ ! -e "$SERVER" ] || abort "Unexpected global Mosey server" ;;
            2ca96f66f06472d2102f64e5c23e0575a08c4a37ce5e2bb2aa7718e4e5b8e8f9)
                old_version=0.2.1
                [ ! -e "$SERVER" ] || abort "Unexpected global Mosey server" ;;
            3ccfc92012f309c412885df80c1236de17dffafc8766155fb01bfa35089e9ccb)
                old_version=0.2.2
                [ ! -e "$SERVER" ] || abort "Unexpected global Mosey server" ;;
            d9deb1532f28091da8c226aaf46cbee1d76fcca4bab87b9f6647794a55167439)
                old_version=0.2.3
                [ ! -e "$SERVER" ] || abort "Unexpected global Mosey server" ;;
            698bc722b96fddc9c1389d7c491e73866974b4a9545aa0e637bd90913da0df71) old_version=0.2.4 ;;
            97f4b4e0c18d44f41d5cd73eeee3a8bd1de688d6113681b164ee203658ef069b) old_version=0.3.0 ;;
            aed3e87a9ec8d96852952582b7241498ec8ed0d07d532504fb473452db2732f5) old_version=0.3.1 ;;
            *)
                grep -Fxq "$runtime_hash" "$MODPATH/upgrade.txt" ||
                    abort "Cannot verify running module. Remove old module and reboot first."
                old_version=release ;;
        esac
        [ "$R/app_v2.xml" -ef "$FILTER" ] &&
        (cd "$M" && sha256sum -c runtime.sha256 >/dev/null) ||
            abort "Cannot verify running files. Remove old module and reboot first."
        for f in "$LIB" "$VINTF"; do
            cmp -s "$f" "$M/system$f" || abort "Conflicting live overlay $f"
        done
        if [ -e "$R/session" ]; then
            case "$old_version" in
                0.1.3|0.2.0) ui_print "- Staging only. Reboot ends the current session." ;;
                *) abort "End the running test and reboot first" ;;
            esac
        fi
        ui_print "- Verified installed module. Reboot after updating." ;;
    *) abort "Unexpected OxygenOS app filter" ;;
esac
set_perm_recursive "$MODPATH/system" 0 0 0755 0644 u:object_r:system_file:s0
set_perm "$MODPATH/server" 0 0 0755 u:object_r:system_file:s0
set_perm "$MODPATH/server/mosey_server" 0 0 0755 u:object_r:system_file:s0
set_perm "$MODPATH/system$LIB" 0 0 0644 u:object_r:system_lib_file:s0
chmod 0755 "$MODPATH"/*.sh "$MODPATH"/bin/* || abort "Cannot set helper modes"
ui_print "- Reboot, unlock and open WebUI in KernelSU."
ui_print "- Switching drivers interrupts Wi-Fi and can reboot your phone."
ui_print "- Stock Wi-Fi at boot. Enabling AirDrop swaps both driver and firmware."
