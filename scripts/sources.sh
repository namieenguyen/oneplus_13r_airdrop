#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p source
sparse() {
  local dir="source/$1" repo="$2" rev="$3"
  shift 3
  if [[ ! -d "$dir/.git" ]]; then
    git init -q "$dir"
    git -C "$dir" remote add origin "https://github.com/$repo.git"
    git -C "$dir" config remote.origin.promisor true
    git -C "$dir" config remote.origin.partialclonefilter blob:none
  fi
  if [[ $(git -C "$dir" rev-parse HEAD 2>/dev/null || :) != "$rev" ]]; then
    git -C "$dir" fetch -q --depth 1 --filter=blob:none --no-tags origin "$rev"
    git -C "$dir" sparse-checkout set "$@"
    git -C "$dir" checkout -q --detach "$rev"
  fi
  git -C "$dir" log -1 --format=%H
}
mapfile -t kernel_paths <kernel/msm.paths
mapfile -t vendor_paths <kernel/vendor.paths
sparse msm OnePlusOSS/android_kernel_oneplus_sm8650 4139ca875d04b0e983ff560324fffb2011241f25 --no-cone "${kernel_paths[@]}"
sparse vendor OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8650 f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9 --cone "${vendor_paths[@]}"
if [[ ${1:-} == --release ]]; then
  sparse s24-ezjb bushman74/SM-S928B-Kernel f860a96daffcb5d6f88838478746119eda829127 --cone vendor/qcom/opensource/wlan
  sparse references/pro HieuTrungMc/x300pro-cn-airdrop ff7e1ad8fe869d7885d3e6c84afea016f2b0c383 --cone module/bin module/src
  sparse references/ultra 34306/AirDropVivoCN d38d17f8956844a07bc74c4642c6f7b2db620eca --cone on-device/payload/system_ext
else
  sparse s24-sparse bushman74/SM-S928B-Kernel 161d1c5bd64d9fd20e6b0af60cb840f50bd574cd --cone vendor/qcom/opensource/wlan
fi
[[ -e vendor ]] || ln -s source/vendor/vendor vendor
