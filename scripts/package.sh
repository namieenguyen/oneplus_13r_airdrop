#!/usr/bin/env bash
# Collect local research binaries. No device connection or loading.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist
llvm-strip --strip-debug -o dist/qca_cld3_kiwi_v2.ko out/wlan/qcacld-3.0/qca_cld3_kiwi_v2.ko
llvm-strip --strip-debug -o dist/wonder.ko out/wlan/wonder/wonder.ko
python3 scripts/verify.py | tee dist/verification.txt
(cd dist && sha256sum qca_cld3_kiwi_v2.ko wonder.ko >SHA256SUMS && sha256sum --check SHA256SUMS)
