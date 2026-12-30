#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/source/tools/usr/bin:$PATH"
K="$PWD/source/msm"
O="$PWD/out/gki"
V="$PWD/source/vendor/vendor/qcom/opensource"
if [[ ${1:-} == --ezjb ]]; then
  shift
  B="$PWD/out/ezjb"
  sha256sum --check --status "$B/.ezjb" || { echo "Use scripts/build_ezjb.sh to stage the EZJB source" >&2; exit 1; }
else
  B="$PWD/out/wlan"
  S="$PWD/source/s24-sparse/vendor/qcom/opensource/wlan"
  if [[ ! -e "$B" ]]; then
    mkdir -p "$B"
    cp -a "$S"/{qcacld-3.0,qca-wifi-host-cmn,fw-api,wonder} "$B/"
    patch -p1 -d "$B" <patches/kiwi-wondertap.patch
    touch "$B/.adapted"
  fi
  [[ -e "$B/.adapted" ]] || { echo "Unpatched or incomplete staging tree" >&2; exit 1; }
  if [[ ! -e "$B/.wonder-he" ]]; then
    patch --batch --forward -p1 -d "$B" <patches/kiwi-wondertap-he.patch
    touch "$B/.wonder-he"
  fi
  if [[ ! -e "$B/.kiwi-rejoin" ]]; then
    patch --batch --forward -p1 -d "$B" <patches/kiwi-rejoin.patch
    touch "$B/.kiwi-rejoin"
  fi
  if [[ ! -e "$B/.kiwi-wonder-recovery" ]]; then
    patch --batch --forward -p1 -d "$B" <patches/kiwi-wonder-recovery.patch
    touch "$B/.kiwi-wonder-recovery"
  fi
fi
Q="$B/qcacld-3.0"
flags=(-C "$K" O="$O" ARCH=arm64 LLVM=1 LLVM_IAS=1 HOSTCC=clang HOSTCXX=clang++ LOCALVERSION= -j"${JOBS:-6}")
cflags="-g0 -D__ANDROID_COMMON_KERNEL__ -I$B/wonder/include"
case "${1:-wifi}" in
wifi)
  make "${flags[@]}" M="$Q" WLAN_ROOT="$Q" MODNAME=qca_cld3_kiwi_v2 CHIP_NAME=kiwi_v2 WLAN_CTRL_NAME=wlan \
    CONFIG_QCA_CLD_WLAN_PROFILE=pineapple_gki_kiwi-v2 CONFIG_QCA_CLD_WLAN=m CONFIG_QCA_WIFI_ISOC=0 CONFIG_QCA_WIFI_2_0=1 \
    CONFIG_WLAN_SAMSUNG_FEATURE=n QCA_WIFI_FTM_NL80211=y CONFIG_IPA_OUT_OF_TREE=y CONFIG_WLAN_TX_MON_2_0=y \
    WLAN_PLATFORM_INC="$V/wlan/platform/inc" DATA_IPA_INC="$V/dataipa/drivers/platform/msm/include" \
    KCFLAGS="$cflags -DNO_HDM_SUPPORT" "${@:2}" ;;
wonder)
  make "${flags[@]}" M="$B/wonder" KCFLAGS="$cflags -DCONFIG_WONDER_SUPPORT -DCONFIG_WONDER_RX_FILTER_SUPPORT" "${@:2}" ;;
*) exit 2 ;;
esac
