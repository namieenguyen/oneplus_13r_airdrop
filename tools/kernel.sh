#!/usr/bin/env bash
# Run after the pinned sparse checkouts are ready.
set -euo pipefail
cd "$(dirname "$0")/.."
K="$PWD/source/msm"
O="$PWD/build/gki"
B="$PWD/build/wlan"
V="$PWD/source/vendor/vendor/qcom/opensource"
D="$PWD/build/cache"
port_patch=patches/kiwi-ezjb.patch
export KBUILD_BUILD_USER=builder KBUILD_BUILD_HOST=localhost
export KBUILD_BUILD_TIMESTAMP="2026-01-01 00:00:00 UTC"
mkdir -p "$O" "$D" build/modules
[[ -e vendor ]] || ln -s source/vendor/vendor vendor
if ! grep -Fq 'const char *next_path;' "$K/tools/lib/bpf/libbpf.c"; then
    patch --batch -F0 -p1 -d "$K" < patches/host-const.patch
fi
"$K/scripts/kconfig/merge_config.sh" -m -O "$O" "$K/arch/arm64/configs/gki_defconfig" "$K/arch/arm64/configs/vendor/pineapple_GKI.config"
"$K/scripts/config" --file "$O/.config" -d WERROR -d LOCALVERSION_AUTO --set-str LOCALVERSION "-android14-11-o-g41d58e50fc53" -d LTO_CLANG -d LTO_CLANG_THIN -d LTO_CLANG_FULL -e LTO_NONE
flags=(-C "$K" O="$O" ARCH=arm64 LLVM=1 LLVM_IAS=1 HOSTCC=clang HOSTCXX=clang++ LOCALVERSION= -j"${JOBS:-4}")
make "${flags[@]}" olddefconfig
make "${flags[@]}" modules_prepare
[[ $(cat "$O/include/config/kernel.release") == 6.1.141-android14-11-o-g41d58e50fc53 ]]
awk '{print $1 "\t" $2 "\t" $3 "\tEXPORT_SYMBOL_GPL\t"}' kernel/abi/symbols.tsv > "$O/Module.symvers"
if [[ ! -e "$B" ]]; then
    mkdir "$B"
    cp -a source/s24-ezjb/vendor/qcom/opensource/wlan/{qcacld-3.0,qca-wifi-host-cmn,fw-api,wonder} "$B/"
    patch --batch --forward -p1 -F0 -d "$B" < "$port_patch"
    sha256sum "$port_patch" > "$B/.patched"
fi
# Older staging trees recorded the old path for the same patch.
read -r staged_digest _ < "$B/.patched"
printf '%s  %s\n' "$staged_digest" "$port_patch" | sha256sum -c -
Q="$B/qcacld-3.0"
cflags="-g0 -fmacro-prefix-map=$PWD=. -D__ANDROID_COMMON_KERNEL__ -I$B/wonder/include"
  make "${flags[@]}" M="$Q" WLAN_ROOT="$Q" MODNAME=qca_cld3_kiwi_v2 CHIP_NAME=kiwi_v2 WLAN_CTRL_NAME=wlan \
    CONFIG_QCA_CLD_WLAN_PROFILE=pineapple_gki_kiwi-v2 CONFIG_QCA_CLD_WLAN=m CONFIG_QCA_WIFI_ISOC=0 CONFIG_QCA_WIFI_2_0=1 \
    CONFIG_WLAN_SAMSUNG_FEATURE=n QCA_WIFI_FTM_NL80211=y CONFIG_IPA_OUT_OF_TREE=y CONFIG_WLAN_TX_MON_2_0=y \
    WLAN_PLATFORM_INC="$V/wlan/platform/inc" DATA_IPA_INC="$V/dataipa/drivers/platform/msm/include" \
    KCFLAGS="$cflags -DNO_HDM_SUPPORT" modules
make "${flags[@]}" M="$B/wonder" KCFLAGS="$cflags -DCONFIG_WONDER_SUPPORT -DCONFIG_WONDER_RX_FILTER_SUPPORT" modules
cp kernel/cache/* "$D/"
make "${flags[@]}" M="$D" WLAN_PLATFORM_ROOT="$V/wlan/platform" KCFLAGS="-fmacro-prefix-map=$PWD=." modules
for obj in "$Q/qca_cld3_kiwi_v2.ko" "$B/wonder/wonder.ko" "$D/kiwi_cache.ko"; do
    llvm-strip --strip-debug -o "build/modules/$(basename "$obj")" "$obj"
done
