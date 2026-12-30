#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/source/tools/usr/bin:$PATH"
make -C "$PWD/source/msm" O="$PWD/out/gki" ARCH=arm64 LLVM=1 LLVM_IAS=1 HOSTCC=clang HOSTCXX=clang++ LOCALVERSION= -j2 -k drivers/base/component.o net/core/dev.o net/core/skbuff.o lib/kstrtox.o fs/libfs.o drivers/char/random.o lib/sort.o
