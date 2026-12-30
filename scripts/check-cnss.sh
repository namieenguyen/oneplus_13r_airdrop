#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/source/tools/usr/bin:$PATH"
V="$PWD/source/vendor/vendor/qcom/opensource"
D="$PWD/out/providers"
P="$D/wlan/platform"
mkdir -p "$D/wlan"
[[ -d "$P" ]] || cp -a "$V/wlan/platform" "$P"
[[ -d "$D/securemsm-kernel" ]] || ln -s "$V/securemsm-kernel" "$D/securemsm-kernel"
mapfile -t cfg < <(grep '^CONFIG_' "$P/cnss2/pineapple_gki_defconfig")
make -C "$PWD/source/msm" O="$PWD/out/gki" ARCH=arm64 LLVM=1 LLVM_IAS=1 HOSTCC=clang HOSTCXX=clang++ LOCALVERSION= -j2 -k \
  M="$P" WLAN_PLATFORM_ROOT="$P" "${cfg[@]}" CONFIG_CNSS_UTILS=m CONFIG_CNSS_GENL=m \
  cnss2/cnss2.o cnss_genl/cnss_nl.o cnss_prealloc/cnss_prealloc.o cnss_utils/cnss_utils.o
