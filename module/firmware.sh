# Only sourced by the runtime package's radio controls. Never by a boot script.
PHY=${FW%/*}/phy_ucode20.elf
AMSS_HASH=069e3a59c42d3279c9eb0d8076a8e941c299e9a3d07b108d69ed80f461e83f54
PHY_HASH=a7ef3252b155babdde281e85ae03c06ca53ba8e4f431ba88c269d2b5482394eb
STOCK_PHY_HASH=83391711fa7cf125a8998f24bc2e87a82bd74d27e82600e4516d8f0f74898774
RAMFW=$R/firmware
platform_ok() {
    local ns pid d f
    target && module_is cnss2 e74535f9c956cabbedc827bf7cc134c8b7a8f847 &&
    module_is mhi 0da25d8fbdfe4dbdc1800ebc2faa7de99b19977c &&
    [ -d /sys/bus/pci/drivers/cnss_pci/0000:01:00.0/mhi_1107_00.01.00 ] &&
    [ "$(digest /odm/etc/wifi/kiwi/bdwlan.b0c)" = a5310f9dcf3600d402513148ac81d193ff785101d9f76af2354f65d079d8b7e4 ] &&
    [ "$(digest /odm/etc/wifi/kiwi/regdb.bin)" = ef4332da4bffac47f1a6134c21816131a2a7242178c4482b3a96e09a5859836e ] &&
    [ "$(digest "${FW%/*}/regdb.bin")" = 2bc1e8f253b44f956508f1bff37373d92a836578ff442470a976e7d4a463e8bd ] ||
        return 1
    ns=$(readlink /proc/1/ns/mnt) && [ -n "$ns" ] &&
    [ "$(readlink /proc/self/ns/mnt)" = "$ns" ] || return 1
    pid=$(pidof ueventd) || return 1
    case "$pid" in ''|*[!0-9]*) return 1 ;; esac
    [ "$(readlink "/proc/$pid/ns/mnt")" = "$ns" ] || return 1
    for d in /etc/firmware /odm/firmware /data/vendor/firmware/update /vendor/firmware \
        /firmware/image /vendor/firmware_mnt/image/qca6490 /data/oplus/fw_update \
        /mnt/vendor/persist/copy /mnt/vendor/persist /odm/etc/wifi; do
        for f in amss20.bin phy_ucode20.elf; do
            [ ! -e "$d/kiwi/$f" ] && [ ! -L "$d/kiwi/$f" ] || return 1
        done
    done
}
cache_step() {
    local n=$1 bytes=0 ok=1
    platform_ok && ! loaded kiwi_cache && radio_safe || return 1
    case "$n" in
        0) module_is "$DRIVER" "$STOCK_ID" || return 1 ;;
        2) module_is "$DRIVER" "$PORT_ID" || return 1 ;;
        1|3)
            ! loaded "$DRIVER" && ! loaded wonder && ! wlan_exists || return 1
            read -r bytes < "$R/ddr.$((n-1))" || return 1
            case "$bytes" in ''|0|*[!0-9]*) return 1 ;; esac ;;
        *) return 1 ;;
    esac
    insert "$M/kernel/kiwi_cache.ko" "mode=$n" "ddr_bytes=$bytes" || {
        say "Cache check $n refused. Check the kiwi_cache kernel log."
        return 1
    }
    module_is kiwi_cache "$CACHE_ID" || { require_reboot; return 1; }
    if [ "$n" = 0 ] || [ "$n" = 2 ]; then
        bytes=$(cat /sys/module/kiwi_cache/parameters/ddr_bytes)
        case "$bytes" in ''|0|*[!0-9]*) ok=0 ;;
            *) echo "$bytes" > "$R/ddr.$n" || ok=0 ;;
        esac
    fi
    remove_known kiwi_cache "$CACHE_ID" || { require_reboot; return 1; }
    [ "$ok" = 1 ] || return 1
    say "Verified cache step $n, DDR $bytes bytes"
}
# Require zero competing mounts, or exactly one read-only mount that we own.
mount_count() {
    awk -v p="$1" -v n="$2" '$5==p {count++; if ($6 ~ /^ro(,|$)/) ro++}
        END {exit !(count+0==n && ro+0==n)}' /proc/self/mountinfo
}
stock_pair() {
    stock_files && [ "$(digest "$PHY")" = "$STOCK_PHY_HASH" ] &&
    mount_count "$PHY" 0 && mount_count "$FW" 0
}
prepare_pair() {
    local file dst
    platform_ok && stock_pair && [ ! -e "$R/transition" ] || return 1
    for file in amss20.bin phy_ucode20.elf; do
        dst="$RAMFW/$file"
        cp "$M/firmware/$file" "$dst" && chown 1000:1000 "$dst" &&
        chmod 0440 "$dst" && /system/bin/chcon u:object_r:firmware_file:s0 "$dst" &&
        /system/bin/ls -Zd "$dst" | grep -q '^u:object_r:firmware_file:s0 ' || return 1
    done
    [ "$(digest "$RAMFW/amss20.bin")" = "$AMSS_HASH" ] &&
    [ "$(digest "$RAMFW/phy_ucode20.elf")" = "$PHY_HASH" ]
}
drop_pair() {
    rm -f "$RAMFW/amss20.bin" "$RAMFW/phy_ucode20.elf" &&
    rmdir "$RAMFW"
}
bind_image() {
    local src="$RAMFW/${1##*/}"
    mount_count "$1" 0 && mount -o bind "$src" "$1" &&
    mount -o remount,bind,ro,nosuid,nodev,noexec "$1" &&
    mount_count "$1" 1 && [ "$src" -ef "$1" ]
}
donor_pair() {
    [ "$RAMFW/amss20.bin" -ef "$FW" ] && [ "$RAMFW/phy_ucode20.elf" -ef "$PHY" ] &&
    mount_count "$FW" 1 && mount_count "$PHY" 1 &&
    [ "$(digest "$FW")" = "$AMSS_HASH" ] && [ "$(digest "$PHY")" = "$PHY_HASH" ]
}
unbind_pair() {
    local dst
    ! loaded "$DRIVER" && ! loaded wonder || return 1
    for dst in "$FW" "$PHY"; do
        if [ "$RAMFW/${dst##*/}" -ef "$dst" ]; then
            umount "$dst" || return 1
        fi
    done
    stock_pair
}
