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
sparse s24-sparse bushman74/SM-S928B-Kernel 161d1c5bd64d9fd20e6b0af60cb840f50bd574cd --cone vendor/qcom/opensource/wlan
[[ -e vendor ]] || ln -s source/vendor/vendor vendor
