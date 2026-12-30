"""Offline checks. Does not load modules or communicate with any device."""
from pathlib import Path
import hashlib
import re
import subprocess
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
GKI = ROOT / 'out/gki'
DIST = ROOT / 'dist'
EZJB = sys.argv[1:2] == ['--ezjb']
if EZJB:
    DIST /= 'ezjb'
PHONE = ROOT / 'inputs'


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def build_id(path):
    match = re.search(r'Build ID: ([a-f0-9]{40})\b', run('llvm-readelf', '-n', path))
    if not match:
        raise ValueError(f'Missing build ID for {path}')
    return match[1]


def symbol_table(path, flag):
    return {name: crc for crc, name in
            (row.split() for row in run("modprobe", flag, path).splitlines())}


def source_versions():
    # Use real provider builds only, never the consumer's modpost output.
    result = {}
    for directory in [GKI, ROOT/'out/providers']:
        for file in directory.rglob('.*.o.cmd'):
            for line in file.read_text(errors="replace").splitlines():
                if line.startswith("#SYMVER "):
                    _, name, crc = line.split()
                    if result.setdefault(name, crc) != crc:
                        raise ValueError(f"two different source versions for {name}")
    return result


def stock_versions():
    result = {}
    for obj in [PHONE/'stock.ko', *sorted((PHONE/'deps').glob('*.ko'))]:
        for kind in (['--show-modversions'] if obj.name == 'stock.ko' else ['--show-modversions', '--show-exports']):
            for name, crc in symbol_table(obj, kind).items():
                if result.setdefault(name, crc) != crc:
                    raise ValueError(f"inconsistent phone CRC for {name}")
    return result


def cnss_callbacks(path):
    """Read ARM64 KCFI type words adjacent to the .500 CNSS callback entries."""
    callbacks = {
        'probe', 'remove', 'idle_restart_cb', 'idle_shutdown_cb', 'reinit',
        'shutdown', 'crash_shutdown', 'suspend', 'resume', 'suspend_noirq',
        'resume_noirq', 'notify_handler', 'uevent', 'update_event', 'get_mode',
        'collect_driver_dump', 'set_thermal_state', 'runtime_suspend', 'runtime_resume',
    }
    sections = run('llvm-readelf', '-SW', path)
    section = re.search(r'\[\s*(\d+)\]\s+\.text\s+PROGBITS\s+0+\s+(\w+)\s+(\w+)', sections)
    if not section:
        raise ValueError(f'No relocatable .text in {path}')
    index, start, length = section.groups()
    data = path.read_bytes()
    result = {}
    for line in run('llvm-readelf', '-sW', path).splitlines():
        row = line.split()
        if len(row) != 8 or row[3] != 'FUNC' or row[6] != index:
            continue
        name = row[7]
        if not name.startswith('pld_pcie_') or name[9:] not in callbacks:
            continue
        offset = int(row[1], 16)
        if not 4 <= offset < int(length, 16):
            raise ValueError(f'Invalid offset for {name}')
        pos = int(start, 16) + offset
        result[name] = int.from_bytes(data[pos-4:pos], 'little')
    if len(result) != len(callbacks):
        raise ValueError(f'Missing CNSS callbacks in {path}: {callbacks - {n[9:] for n in result}}')
    return result


def check(path, stock, source):
    module = path.stem
    version = run('modinfo', '-F', 'vermagic', path)
    if version.split()[0] != RELEASE or 'modversions' not in version:
        raise ValueError(f'Unexpected release: {version}')
    if run('modinfo', '-F', 'name', path) != module:
        raise ValueError(f'Unexpected module name for {path}')
    if 'AArch64' not in run('llvm-readelf','-h',path):
        raise ValueError(f'Unexpected architecture for {path}')
    data = path.read_bytes()
    required = [b'kiwi-wondertap']
    if module == "qca_cld3_kiwi_v2":
        required += [b'wondertap%d', b'wlan_hdd_wondertap_register_ops']
        if EZJB:
            expected = cnss_callbacks(PHONE/'stock.ko')
            actual = cnss_callbacks(path)
            for callback, value in expected.items():
                if actual[callback] != value:
                    raise ValueError(f'KCFI mismatch for {callback}: {actual[callback]:#x} vs stock {value:#x}')
            print(f'CNSS PCIe callback KCFI type IDs match stock: {len(expected)}')
            required += [b'5.2.1.139P-260723A', b'WLAN.HMT.2.0.c3-01013-', b'kiwi_wonder_fault',
                         b'kiwi_rejoin_mhz', b'Wonder disabled: missing or unexpected KIWI firmware ID']
        else:
            required.append(b'5.2.1.110C-260325A')
    for marker in required:
        if marker not in data:
            raise ValueError(f'{module} is missing {marker!r}')
    versions = symbol_table(path, '--show-modversions')
    imports = set(run('llvm-nm', '-uj', path).splitlines())
    if imports | {'module_layout'} != versions.keys():
        raise ValueError(f'{module}: version records do not cover the imported symbols')
    counts = Counter()
    rows = ['symbol\tprovider\tmodule_crc\tstock_crc\tsource_crc']
    for name, crc in sorted(versions.items()):
        if name not in PROVIDERS:
            raise ValueError(f'{module}: missing provider for {name}')
        refs = stock.get(name), source.get(name)
        if not any(refs) or any(x and x != crc for x in refs):
            raise ValueError(f'{module}: {name} has conflicting CRCs {crc}, {refs}')
        kind = 'both' if all(refs) else ('stock_only' if refs[0] else 'source_only')
        counts[kind] += 1
        rows.append('\t'.join([name, PROVIDERS[name], crc, refs[0] or '-', refs[1] or '-']))
    (DIST / f'{module}.tsv').write_text('\n'.join(rows)+'\n')
    print(f'{module}: {len(imports)} imports + module_layout, {len(versions)} version records')
    print(f'  Both stock and independently regenerated: {counts["both"]}')
    print(f'  Stock reference only: {counts["stock_only"]}')
    print(f'  Kernel source only: {counts["source_only"]}')
    print(f'  Dependencies: {run("modinfo", "-F", "depends", path)}')
    print(f'  Release: {version}')
    print(f'  SHA-256: {hashlib.sha256(data).hexdigest()}')


if __name__ == "__main__":
    RELEASE = (PHONE / 'phone.txt').read_text().splitlines()[0]
    PROVIDERS = dict(row.split() for row in (PHONE / 'runtime-exports.txt').read_text().splitlines())
    stock, source = stock_versions(), source_versions()
    common = stock.keys() & source.keys()
    print(f'Provider version comparisons, by symbol: {len(common)}')
    conflicts = [n for n in common if source[n] != stock[n]]
    if conflicts:
        raise ValueError(f'Source and stock differ on {len(conflicts)} symbols: {sorted(conflicts)}')
    print('No conflicting provider versions found.')
    for name in (sys.argv[2 if EZJB else 1:] or ['qca_cld3_kiwi_v2','wonder']):
        check(DIST/f'{name}.ko', stock, source)
    print('Offline checks only. Stock version records are also partial build inputs.')
    print('No load, firmware interaction, Wi-Fi traffic, or AirDrop transfer was tested.')
