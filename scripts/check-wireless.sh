#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/source/tools/usr/bin:$PATH"
make -C "$PWD/source/msm" O="$PWD/out/gki" ARCH=arm64 LLVM=1 LLVM_IAS=1 HOSTCC=clang HOSTCXX=clang++ LOCALVERSION= -j2 net/wireless/cfg80211.o net/mac80211/mac80211.o
