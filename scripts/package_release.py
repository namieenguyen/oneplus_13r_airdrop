"""Assemble the current KernelSU module from checked release inputs."""
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile
from zipfile import ZipFile

from package_ezjb import pins as firmware_hashes
from verify import build_id, cnss_callbacks, run, symbol_table

FIRMWARE_ARCHIVE = Path('inputs/archives/airdrop-S918WVLU8GZIF-2.tar.gz')
FIRMWARE_ARCHIVE_HASH = 'deed1ee54334dbbf6086d2aa0d194183006826913a662900377f3760d7966e1c'
KERNEL_RELEASE = '6.1.141-android14-11-o-g41d58e50fc53'
RELEASES = 'https://github.com/namieenguyen/oneplus_13r_airdrop/releases'
VERSION = r'(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}'


def release_info(data):
    props = data.decode().splitlines()

    def field(key):
        value, = (line.split('=', 1)[1] for line in props if line.startswith(key + '='))
        return value

    version, code = field('version'), field('versionCode')
    if field('id') != 'kiwi_mosey_13r' or not re.fullmatch(VERSION, version):
        raise ValueError('Unexpected module ID or version')
    if not re.fullmatch(r'[1-9][0-9]*', code) or int(code) > 2147483647:
        raise ValueError('Invalid versionCode')
    return version, int(code)


def upgrade_list(previous, code):
    # Only the new ZIP supplies trusted hashes. Never use an installed allowlist.
    hashes = set(Path('module/upgrade.txt').read_text().splitlines())
    if previous:
        with ZipFile(previous) as old:
            version, old_code = release_info(old.read('module.prop'))
            if code <= old_code:
                raise ValueError('versionCode must exceed the latest published release')
            if version != '1.0.0':
                hashes.update(old.read('upgrade.txt').decode().splitlines())
            hashes.add(sha256(old.read('runtime.sha256')).hexdigest())
    if not hashes or any(not re.fullmatch(r'[0-9a-f]{64}', digest) for digest in hashes):
        raise ValueError('Invalid upgrade fingerprint')
    return ('\n'.join(sorted(hashes)) + '\n').encode()


def write_update(archive, props):
    version, code = release_info(props)
    base = f'{RELEASES}/download/v{version}'
    update = dict(version=version, versionCode=code, zipUrl=f'{base}/{archive.name}',
                  changelog=f'{base}/CHANGELOG.md')
    archive.with_name('update.json').write_text(json.dumps(update, indent=2) + '\n')
    archive.with_name('CHANGELOG.md').write_bytes(Path('CHANGELOG.md').read_bytes())


def add_firmware(files):
    if sha256(FIRMWARE_ARCHIVE.read_bytes()).hexdigest() != FIRMWARE_ARCHIVE_HASH:
        raise ValueError(f'Unexpected firmware archive hash: {FIRMWARE_ARCHIVE}')
    with tarfile.open(FIRMWARE_ARCHIVE, 'r:gz') as archive:
        for name, expected in firmware_hashes.items():
            member = archive.getmember(f'fw/{name}')
            if not member.isfile():
                raise ValueError(f'Expected a regular firmware file: {member.name}')
            with archive.extractfile(member) as item:
                data = item.read()
            if sha256(data).hexdigest() != expected:
                raise ValueError(f'Unexpected firmware hash: {name}')
            files[f'firmware/{name}'] = data


def check_module(path, abi):
    vermagic = run('modinfo', '-F', 'vermagic', path).split()
    if (vermagic[:1] != [KERNEL_RELEASE] or 'modversions' not in vermagic
            or run('modinfo', '-F', 'name', path) != path.stem
            or 'AArch64' not in run('llvm-readelf', '-h', path)):
        raise ValueError(f'Unexpected kernel module identity: {path}')
    versions = symbol_table(path, '--show-modversions')
    imports = set(run('llvm-nm', '-uj', path).splitlines())
    if versions.keys() != imports | {'module_layout'}:
        raise ValueError(f'Incomplete symbol version records: {path}')
    conflicts = sorted(name for name, crc in versions.items() if abi.get(name) != int(crc, 16))
    if conflicts:
        raise ValueError(f'Symbol versions differ from the target ABI in {path}: {", ".join(conflicts)}')


def add_release(files, include, previous=None):
    props = files['module.prop']
    version, code = release_info(props)
    urls = re.findall(r'^updateJson=(.*)$', props.decode(), re.MULTILINE)
    if urls != [f'{RELEASES}/latest/download/update.json']:
        raise ValueError('Unexpected KernelSU update URL')
    if not Path('CHANGELOG.md').read_text().startswith(f'# OnePlus 13R v{version}\n'):
        raise ValueError('Update CHANGELOG.md for this release')
    files['upgrade.txt'] = upgrade_list(previous, code)

    abi = {name: int(crc, 16) for crc, name, _ in
           (row.split() for row in Path('kernel/abi/symbols.tsv').read_text().splitlines())}
    callbacks = {name: int(word, 16) for name, word in
                 (row.split() for row in Path('kernel/abi/cnss.tsv').read_text().splitlines())}
    modules = (
        ('qca_cld3_kiwi_v2', 'target.sh', 'PORT_ID'),
        ('wonder', 'target.sh', 'WONDER_ID'),
        ('kiwi_cache', 'radio.sh', 'CACHE_ID'),
    )
    for name, script, variable in modules:
        path = Path('build/modules') / f'{name}.ko'
        check_module(path, abi)
        if name == 'qca_cld3_kiwi_v2' and cnss_callbacks(path) != callbacks:
            raise ValueError(f'CNSS PCIe callback type IDs differ from the target ABI: {path}')
        include(f'kernel/{path.name}', path)
        key = variable.encode() + b'='
        files[script], count = re.subn(rb'(?m)^' + key + rb'[0-9a-f]{40}$',
                                      key + build_id(path).encode(), files[script])
        if count != 1:
            raise ValueError(f'Expected one {variable} assignment in {script}')

    add_firmware(files)
    for source in ('patches/kiwi-ezjb.patch', 'patches/host-const.patch', 'tools/kernel.sh',
                   'kernel/abi/symbols.tsv', 'kernel/abi/cnss.tsv',
                   'kernel/cache/Kbuild', 'kernel/cache/kiwi_cache.c'):
        include(f'sources/{source}', source)
