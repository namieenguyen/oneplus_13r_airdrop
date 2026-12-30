"""Construct a partial external-module build catalog from stock build artifacts.
These CRCs are build inputs, not an independent proof of ABI compatibility.
"""
from pathlib import Path
import subprocess
from collections import Counter
root = Path(__file__).resolve().parents[1]
inputs = root / "inputs"
out = root / "out/gki"
providers = dict(line.split() for line in (inputs/"runtime-exports.txt").read_text().splitlines())
versions = {}
origins = {}
def read(obj, flag):
    data = subprocess.check_output(["modprobe", flag, str(obj)], text=True)
    for line in data.splitlines():
        crc, name = line.split()
        if name not in providers:
            continue
        if name in versions and versions[name] != crc:
            raise ValueError(f"{name}: {versions[name]} vs {crc} in {obj}")
        versions[name] = crc
        origins.setdefault(name, set()).add(f"{obj.name}:{flag[7:]}")
for dep in sorted((inputs/"deps").glob("*.ko")):
    read(dep, "--show-exports")
    read(dep, "--show-modversions")
read(inputs/"stock.ko", "--show-modversions")
# Only add kernel functions compiled from this device's matching kernel sources.
# Do not accept missing names or conflicting reference CRCs.
for obj in ["net/core/dev", "net/core/skbuff", "lib/kstrtox", "lib/sort", "drivers/char/random", "fs/libfs"]:
    file = out/Path(obj).parent/("."+Path(obj).name+".o.cmd")
    for line in file.read_text().splitlines():
        if not line.startswith("#SYMVER "):
            continue
        _, name, crc = line.split()
        if providers.get(name) != "vmlinux":
            continue
        if name in versions and versions[name] != crc:
            raise ValueError(f"source mismatch for {name}: {crc} != {versions[name]}")
        versions[name] = crc
        origins.setdefault(name,set()).add(obj+".c")
with (out/"Module.symvers").open("w") as catalog, (out/"symbol-origins.tsv").open("w") as sources:
    for name, crc in sorted(versions.items()):
        # Stock version tables don't specify license type; use the stricter class.
        catalog.write(f"{crc}\t{name}\t{providers[name]}\tEXPORT_SYMBOL_GPL\t\n")
        sources.write(f"{name}\t{','.join(sorted(origins[name]))}\n")
print(len(versions), "reference CRCs from stock objects and OnePlus kernel sources")
print(Counter(providers[n] for n in versions))
