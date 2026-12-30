# OxygenOS 16.0.10.500, captured on CPH2645.
DRIVER=qca_cld3_kiwi_v2
STOCK=/vendor_dlkm/lib/modules/$DRIVER.ko
STOCK_ID=1baf6ae581cd9c2716cc2b424818b3fa4ed11dbe
PORT_ID=c400666e8b9809acb8ad8a6c5817dbd4e4ffe4c1
WONDER_ID=e5d1712351e97cf1d28ed9d8a5df321a1bf0a66a
APK=/system_ext/priv-app/MoseyApp/MoseyApp.apk
FILTER=/my_stock/etc/config/app_v2.xml
ORIG=76dbdadda84ad3fe7820ae4a8f32878fd79b2feed021a73f976ecc324e66f117
EDIT=9e1b3e51f4e68b49c442ea313469e9ed1f6713f9ef05e7263d7aa09ceb2d8373
FW=/vendor/firmware_mnt/image/kiwi/amss20.bin
SERVER=/system_ext/bin/mosey_server
LIB=/system_ext/lib64/libmosey_daemon_ffi.so
VINTF=/system_ext/etc/vintf/manifest/manifest_mosey.xml
SVC=com.google.android.moseyservice.IMoseyService/default
PKG=com.google.android.mosey
COMP=$PKG/.ExternalSharingService
BB=/data/adb/ksu/bin/busybox
R=/dev/kiwi_mosey_13r
M=/data/adb/modules/kiwi_mosey_13r
digest() { sha256sum "$1" | awk '{print $1}'; }
prop() { /system/bin/getprop "$1"; }
target() {
    [ "$(prop ro.product.model)" = CPH2645 ] &&
    [ "$(prop ro.product.device)" = OP5D3BL1 ] &&
    [ "$(prop ro.product.cpu.abi)" = arm64-v8a ] &&
    [ "$(prop ro.build.version.sdk)" = 36 ] &&
    [ "$(prop ro.build.display.id)" = 'CPH2645_16.0.10.500(EX01)' ] &&
    [ "$(cat /proc/sys/kernel/osrelease)" = 6.1.141-android14-11-o-g41d58e50fc53 ] &&
    [ "$(cat /sys/fs/selinux/enforce)" = 1 ]
}
stock_files() {
    [ "$(digest "$APK")" = 8ddb871f9a4df13181de71a89dcbec9f05ff7a2c9c0519f88e5851e6e7765d14 ] &&
    [ "$(digest "$STOCK")" = e600a28ee8c4f5e3dd50b33237c278f776cce3d7d2cb4a58dde0e570f8825185 ] &&
    [ "$(digest "$FW")" = 4d8b34c21ceef08924989b07227a73e345befcae871f876e492a5676481ecdbf ]
}
edit_filter() {
    [ "$(digest "$1")" = "$ORIG" ] &&
    sed 's/<disable pkg="com\.google\.android\.mosey"/<enable pkg="com.google.android.mosey"/' "$1" > "$2" &&
    [ "$(digest "$2")" = "$EDIT" ]
}
