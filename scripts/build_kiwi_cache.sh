#!/usr/bin/env bash
# Local build only. Does not load the helper.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/source/tools/usr/bin:$PATH"
D="$PWD/out/kiwi_cache"
P="$PWD/source/vendor/vendor/qcom/opensource/wlan/platform"
[[ $(git -C source/msm rev-parse HEAD) == 4139ca875d04b0e983ff560324fffb2011241f25 ]]
[[ $(git -C source/vendor rev-parse HEAD) == f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9 ]]
[[ $(cat out/gki/include/config/kernel.release) == 6.1.141-android14-11-o-g41d58e50fc53 ]]
mkdir -p "$D" dist/runtime
echo 'bd884581415d1f577f4c53eb72fb88b08851431de121a36dbad7e1cbc79bad22  inputs/kiwi-mhi.ko' | sha256sum -c -
echo 'cfce73bc50da6461cf82828b0c53524a08a4962b230cb72a8108ad3a9f2ba241  inputs/deps/cnss2.ko' | sha256sum -c -
cp kernel/cache/* "$D/"
modprobe --show-exports "$PWD/inputs/kiwi-mhi.ko" | awk '$2=="mhi_bdf_to_controller" {printf "%s\t%s\tmhi\tEXPORT_SYMBOL_GPL\t\n",$1,$2}' > "$D/extra.symvers"
make -C "$PWD/source/msm" O="$PWD/out/gki" ARCH=arm64 LLVM=1 LLVM_IAS=1 HOSTCC=clang HOSTCXX=clang++ LOCALVERSION= \
    M="$D" KBUILD_EXTRA_SYMBOLS="$D/extra.symvers" WLAN_PLATFORM_ROOT="$P" modules
llvm-strip --strip-debug -o dist/runtime/kiwi_cache.ko "$D/kiwi_cache.ko"
