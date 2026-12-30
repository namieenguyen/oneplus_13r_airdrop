#!/usr/bin/env bash
# Rebuild in this workspace with the captured, read-only device references.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$PWD/source/tools/usr/bin:$PATH"
mkdir -p logs dist
for tool in clang ld.lld llvm-strip llvm-nm llvm-readelf python3 modprobe modinfo bc make flex bison patch; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
for file in inputs/{stock.ko,phone.config,phone.txt,runtime-exports.txt} inputs/deps/{cnss2,cnss_nl,cnss_prealloc,cnss_utils,ipam,cfg80211,mac80211}.ko; do
    test -s "$file" || { echo "Missing offline build reference $file" >&2; exit 1; }
done
if [[ ! -f source/msm/Makefile || ! -d source/vendor/vendor || ! -d source/s24-sparse/vendor ]]; then
    bash scripts/sources.sh
fi
for target in prepare check-kernel check-wireless check-cnss check-ipa; do
    echo "Running $target"
    bash "scripts/$target.sh" >"logs/rebuild-$target.log" 2>&1 || { tail -30 "logs/rebuild-$target.log"; exit 1; }
done
python3 scripts/symvers.py
bash scripts/build.sh wifi modules 2>&1 | tee logs/rebuild-wifi.log
bash scripts/build.sh wonder modules 2>&1 | tee logs/rebuild-wonder.log
bash scripts/package.sh
