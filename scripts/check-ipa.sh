#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/source/tools/usr/bin:$PATH"
V="$PWD/source/vendor/vendor/qcom/opensource"
D="$PWD/out/providers"
mkdir -p "$D"
[[ -d "$D/dataipa" ]] || cp -a "$V/dataipa" "$D/"
flags=(-C "$PWD/source/msm" O="$PWD/out/gki" ARCH=arm64 LLVM=1 LLVM_IAS=1 HOSTCC=clang HOSTCXX=clang++ LOCALVERSION= -j2 -k)
make "${flags[@]}" M="$D/dataipa/drivers/platform/msm" ipa/ipa_clients/ipa_wdi3.o ipa/ipa_v3/{ipa,ipa_intf,ipa_dp,ipa_utils,ipa_uc_wdi}.o
make "${flags[@]}" drivers/iommu/qcom-iommu-util.o drivers/soc/qcom/qcom_va_minidump.o kernel/sched/walt/walt.o
