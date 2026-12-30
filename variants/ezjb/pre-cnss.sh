#!/system/bin/sh
# For a serialized init step in a dedicated test boot only. No live updates.
# The caller must hold CNSS and WLAN module loading until this step returns.
set -eu
PATH=/system/bin
export PATH
die() { echo "KIWI EZJB: $*" >&2; exit 1; }
check_hash() {
    result=$(sha256sum "$1") || die "cannot read $1"
    [ "${result%% *}" = "$2" ] || die "unexpected file $1"
}
idle() {
    [ -d /sys/module ] && [ -r /proc/modules ] &&
    [ ! -e /sys/module/cnss2 ] && [ ! -e /sys/module/qca_cld3_kiwi_v2 ] &&
    [ ! -e /sys/module/wonder ] && [ ! -e /sys/class/net/wlan0 ] &&
    [ "$(getprop sys.boot_completed)" != 1 ]
}
[ "$#" = 1 ] && [ "$1" = --before-cnss ] || die "early init only"
namespace=$(readlink /proc/1/ns/mnt) || die "cannot inspect init namespace"
[ "$(id -u)" = 0 ] && [ -n "$namespace" ] && [ "$(readlink /proc/self/ns/mnt)" = "$namespace" ] ||
    die "requires init mount namespace"
[ "$(getprop ro.product.model)" = CPH2645 ] &&
[ "$(getprop ro.product.device)" = OP5D3BL1 ] &&
[ "$(getprop ro.build.display.id)" = 'CPH2645_16.0.10.500(EX01)' ] &&
[ "$(getprop ro.build.version.sdk)" = 36 ] &&
[ "$(cat /proc/sys/kernel/osrelease)" = 6.1.141-android14-11-o-g41d58e50fc53 ] &&
[ "$(cat /sys/fs/selinux/enforce)" = 1 ] || die "wrong target"
idle || die "too late for a cold firmware load"
cd /vendor/etc/kiwi-ezjb || die "missing test payload"
fw=/vendor/firmware_mnt/image/kiwi
driver=/vendor_dlkm/lib/modules/qca_cld3_kiwi_v2.ko
amss=$fw/amss20.bin
phy=$fw/phy_ucode20.elf
check_hash "$driver" e600a28ee8c4f5e3dd50b33237c278f776cce3d7d2cb4a58dde0e570f8825185
check_hash "$amss" 4d8b34c21ceef08924989b07227a73e345befcae871f876e492a5676481ecdbf
check_hash "$phy" 83391711fa7cf125a8998f24bc2e87a82bd74d27e82600e4516d8f0f74898774
for dst in "$phy" "$amss" "$driver"; do
    src=${dst##*/}
    [ -f "$src" ] && [ ! -L "$src" ] && [ -s "$dst" ] && [ ! -L "$dst" ] ||
        die "missing or indirect file $dst"
    old=$(ls -Zd "$dst") || die "cannot read stock label"
    new=$(ls -Zd "$src") || die "cannot read payload label"
    case "$old" in u:object_r:*:s0*) ;; *) die "missing SELinux label" ;; esac
    [ "${old%% *}" = "${new%% *}" ] || die "SELinux label mismatch for $dst"
done
check_hash amss20.bin @AMSS@
check_hash phy_ucode20.elf @PHY@
check_hash qca_cld3_kiwi_v2.ko @DRIVER@
bound=''
rollback() {
    for target in $bound; do
        umount "$target" || echo "KIWI EZJB: rollback failed on $target, abort test boot" >&2
    done
}
trap rollback EXIT
trap 'exit 1' HUP INT TERM
stage() {
    idle || die "WLAN initialization has started"
    mount -o bind "${1##*/}" "$1" || die "cannot bind $1"
    bound="$1 $bound"
    mount -o remount,bind,ro,nosuid,nodev,noexec "$1" || die "cannot protect $1"
    check_hash "$1" "$2"
}
stage "$phy" @PHY@
stage "$amss" @AMSS@
stage "$driver" @DRIVER@
idle || die "WLAN initialization raced staging"
trap - EXIT HUP INT TERM
echo "KIWI EZJB staged. Wonder remains unloaded."
