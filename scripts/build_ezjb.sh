#!/usr/bin/env bash
# Offline OnePlus 13R module build once the source checkout is populated.
set -euo pipefail
cd "$(dirname "$0")/.."
rev=f860a96daffcb5d6f88838478746119eda829127
repo=source/s24-ezjb
wlan=vendor/qcom/opensource/wlan
stage=out/ezjb
mkdir -p logs dist/ezjb
if [[ ! -d "$repo/.git" ]]; then
    git init -q "$repo"
    git -C "$repo" remote add origin https://github.com/bushman74/SM-S928B-Kernel.git
    git -C "$repo" config remote.origin.promisor true
    git -C "$repo" config remote.origin.partialclonefilter blob:none
    git -C "$repo" sparse-checkout set "$wlan"
fi
if ! git -C "$repo" rev-parse --verify HEAD >/dev/null 2>&1; then
    git -C "$repo" fetch --depth 1 --filter=blob:none --no-tags origin "$rev"
    git -C "$repo" checkout --detach "$rev"
fi
[[ $(git -C "$repo" rev-parse HEAD) == "$rev" && -z $(git -C "$repo" status --porcelain -- "$wlan") ]] ||
    { echo "Expected an unmodified EZJB WLAN checkout" >&2; exit 1; }
[[ $(git -C source/vendor rev-parse HEAD) == f1700a36ceeae0f0ef76ea2ddeeda7da38c8c6f9 ]]
[[ $(git -C source/msm rev-parse HEAD) == 4139ca875d04b0e983ff560324fffb2011241f25 ]]
[[ -s out/gki/Module.symvers && $(cat out/gki/include/config/kernel.release) == 6.1.141-android14-11-o-g41d58e50fc53 ]] ||
    { echo "Missing prepared OnePlus .500 kernel and module versions" >&2; exit 1; }
if [[ ! -e "$stage" ]]; then
    mkdir "$stage"
    cp -a "$repo/$wlan"/{qcacld-3.0,qca-wifi-host-cmn,fw-api,wonder} "$stage/"
    patch --batch --forward -p1 -F0 -d "$stage" <patches/kiwi-ezjb.patch
    sha256sum patches/kiwi-ezjb.patch >"$stage/.ezjb"
fi
sha256sum --check "$stage/.ezjb" ||
    { echo "Move the old out/ezjb staging tree aside and rebuild" >&2; exit 1; }
python3 tests/test_wonder_recovery.py --ezjb
python3 tests/test_kiwi_rejoin.py --ezjb
for part in wifi wonder; do
    bash scripts/build.sh --ezjb "$part" modules 2>&1 | tee "logs/ezjb-$part.log"
done
for mod in "$stage"/{qcacld-3.0/qca_cld3_kiwi_v2,wonder/wonder}.ko; do
    llvm-strip --strip-debug -o "dist/ezjb/$(basename "$mod")" "$mod"
done
python3 scripts/verify.py --ezjb | tee dist/ezjb/verification.txt
python3 scripts/package_ezjb.py
python3 tests/test_ezjb.py
