"""Offline KernelSU feed and upgrade checks. Optional arguments are the old and new ZIPs."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0, str(root / 'scripts'))
from package_release import RELEASES, release_info, upgrade_list, write_update


def check_feed(tmp):
    props = Path('module/module.prop').read_bytes()
    version, code = release_info(props)
    assert code > 10000
    assert f'updateJson={RELEASES}/latest/download/update.json' in props.decode().splitlines()
    archive = tmp / f'QuickShare-AirDrop-13R-CPH2645-500-v{version}.zip'
    write_update(archive, props)
    base = f'{RELEASES}/download/v{version}'
    assert json.loads((tmp / 'update.json').read_text()) == {
        'version': version, 'versionCode': code,
        'zipUrl': f'{base}/{archive.name}', 'changelog': f'{base}/CHANGELOG.md',
    }
    assert (tmp / 'CHANGELOG.md').read_bytes() == Path('CHANGELOG.md').read_bytes()

    # A user who skips a version must still be able to upgrade.
    history = upgrade_list(None, code)
    for step in range(2):
        previous = tmp / f'{step}.zip'
        manifest = f'manifest {step}'.encode()
        with ZipFile(previous, 'w') as z:
            z.writestr('module.prop', f'id=kiwi_mosey_13r\nversion=2.0.{step}\nversionCode={20000+step}\n')
            z.writestr('runtime.sha256', manifest)
            z.writestr('upgrade.txt', history)
        history = upgrade_list(previous, 20001 + step)
    for step in range(2):
        assert sha256(f'manifest {step}'.encode()).hexdigest().encode() in history
    for invalid in (20000, 20001):
        try:
            upgrade_list(previous, invalid)
        except ValueError as error:
            assert 'versionCode' in str(error)
        else:
            raise AssertionError('Accepted a non-increasing versionCode')
    print('PASS release URLs, numeric version code, skipped upgrades and rollback rejection')


def check_installer(tmp, previous, current):
    busybox = shutil.which('busybox') or str(root / 'out/busybox')
    live, stage = tmp / 'live', tmp / 'stage'
    with ZipFile(previous) as old, ZipFile(current) as new:
        old.extractall(live)
        new.extractall(stage)
        assert new.read('module.prop') == Path('module/module.prop').read_bytes()
        assert new.read('customize.sh') == Path('module/customize.sh').read_bytes()
        assert b'  upgrade.txt\n' in new.read('payload.sha256')
        assert b'  upgrade.txt\n' not in new.read('runtime.sha256')
    metadata = json.loads(Path(current).with_name('update.json').read_text())
    assert metadata['zipUrl'].endswith('/' + Path(current).name)
    # Simulate the KernelSU staging directory, boot filter and live system mounts.
    shutil.copytree(live / 'system', tmp / 'mounted')
    shell = (stage / 'customize.sh').read_text().replace('/data/adb/ksu/bin/busybox', busybox)
    shell = shell.replace('/data/adb/modules_update/kiwi_mosey_13r', '$MODPATH')
    shell = shell.replace('. "$MODPATH/target.sh"', '''
. "$MODPATH/target.sh"
target() { :; }
stock_files() { :; }
M=$2
R=$3
FILTER=$R/app_v2.xml
EDIT=$(digest "$FILTER")
''').replace('cmp -s "$f"', 'cmp -s "$R/mounted$f"')
    mock = '''
MODPATH=$1
KSU=true
abort() { echo "$*"; exit 1; }
ui_print() { echo "$*"; }
set_perm_recursive() { :; }
set_perm() { :; }
'''
    def install(expected, message):
        p = subprocess.run([busybox, 'ash', '-c', mock + shell, 'test', stage, live, tmp],
                           capture_output=True, text=True, check=False)
        assert p.returncode == expected and message in p.stdout, p.stdout + p.stderr

    (tmp / 'app_v2.xml').write_text('enabled')
    install(0, 'Verified installed module')
    (tmp / 'session').touch()
    install(1, 'End the running test')
    (tmp / 'session').unlink()
    (live / 'control.sh').write_text('tampered')
    install(1, 'Cannot verify running files')
    (live / 'runtime.sha256').write_text('unrecognized')
    install(1, 'Cannot verify running module')
    (stage / 'upgrade.txt').write_text('tampered')
    install(1, 'Invalid payload')
    print('PASS staged upgrade, active session, modified file and unknown manifest')


with TemporaryDirectory() as directory:
    check_feed(Path(directory))
    if len(sys.argv) > 1:
        check_installer(Path(directory), *sys.argv[1:])
