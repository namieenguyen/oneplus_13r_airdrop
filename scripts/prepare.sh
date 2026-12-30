#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/source/tools/usr/bin:$PATH"
K="$PWD/source/msm"
O="$PWD/out/gki"
[[ -e vendor ]] || ln -s source/vendor/vendor vendor
if ! grep -Fq 'const char *next_path;' "$K/tools/lib/bpf/libbpf.c"; then
  patch -p1 -d "$K" < patches/host-const.patch
fi
mkdir -p "$O"
"$K/scripts/kconfig/merge_config.sh" -m -O "$O" "$K/arch/arm64/configs/gki_defconfig" "$K/arch/arm64/configs/vendor/pineapple_GKI.config"
"$K/scripts/config" --file "$O/.config" -d WERROR -d LOCALVERSION_AUTO --set-str LOCALVERSION "$(sed -n 's/^CONFIG_LOCALVERSION="\(.*\)"/\1/p' inputs/phone.config)" -d LTO_CLANG -d LTO_CLANG_THIN -d LTO_CLANG_FULL -e LTO_NONE
flags=(-C "$K" O="$O" ARCH=arm64 LLVM=1 LLVM_IAS=1 HOSTCC=clang HOSTCXX=clang++ LOCALVERSION=)
make "${flags[@]}" olddefconfig
make "${flags[@]}" -j3 modules_prepare
make "${flags[@]}" -j3 net/wireless/core.o drivers/base/component.o lib/kstrtox.o net/core/dev.o
grep -hE '^#SYMVER (wiphy_new_nm|component_bind_all|dev_get_by_name|netif_carrier_on) ' "$O"/{net/wireless/.core,drivers/base/.component,net/core/.dev}.o.cmd
