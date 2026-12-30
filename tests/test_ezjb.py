"""Exercise the packaged early-init hook on temporary files. No real mounts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from package_ezjb import archive, collect, prefix, root

files = collect()
with tarfile.open(archive) as tar:
    assert sorted(tar.getnames()) == sorted(files)
    for name, data in files.items():
        assert tar.extractfile(name).read() == data
assert {k.split('/')[-1] for k in files if k.startswith(prefix)} == {
    'amss20.bin', 'phy_ucode20.elf', 'qca_cld3_kiwi_v2.ko', 'pre-cnss.sh'}
assert not any('regdb' in k or 'bdwlan' in k or 'mhifix' in k for k in files)

body = files[prefix + 'pre-cnss.sh'].decode()
body = body.replace('PATH=/system/bin', 'PATH=/usr/bin:/bin')
# Redirect only path roots, including /proc/sys without rewriting its inner /sys.
body = re.sub(r'(?<![\w/])/(?=vendor(?:_dlkm)?/|sys/|proc/)', '$R/', body)
fake = r'''
getprop() {
    case "$1" in
    ro.product.model) echo CPH2645 ;;
    ro.product.device) echo OP5D3BL1 ;;
    ro.build.display.id) if [ "$TEST" = ota ]; then echo wrong; else echo 'CPH2645_16.0.10.500(EX01)'; fi ;;
    ro.build.version.sdk) echo 36 ;;
    sys.boot_completed) if [ "$TEST" = late ]; then echo 1; else echo 0; fi ;;
    esac
}
readlink() {
    case "$TEST:$1" in
        namespace:*/proc/self/ns/mnt) echo 'mnt:[2]' ;;
        *) echo 'mnt:[1]' ;;
    esac
}
id() { echo 0; }
# Root ADB on this phone reports a different release through uname.
uname() { echo 6.1.141-android14-6-g84168689-ab64213306; }
ls() {
    if [ "$TEST" = label ] && [ "$2" = amss20.bin ]; then echo "u:object_r:bad:s0 $2"
    else echo "u:object_r:firmware:s0 $2"; fi
}
sha256sum() {
    case "$(head -c 5 "$1")" in
    STOCK) case "$1" in
        *amss20.bin) echo "4d8b34c21ceef08924989b07227a73e345befcae871f876e492a5676481ecdbf  $1" ;;
        *phy_ucode20.elf) echo "83391711fa7cf125a8998f24bc2e87a82bd74d27e82600e4516d8f0f74898774  $1" ;;
        *ko) echo "e600a28ee8c4f5e3dd50b33237c278f776cce3d7d2cb4a58dde0e570f8825185  $1" ;;
        esac ;;
    *) command sha256sum "$1" ;;
    esac
}
mount() {
    case "$2" in
    bind)
        echo "+$3" >>"$R/log"
        mv "$4" "$4.bak" && cp "$3" "$4" || return 1
        if [ "$TEST" = race ]; then mkdir -p "$R/sys/module/cnss2"; fi ;;
    remount,bind,ro,nosuid,nodev,noexec)
        case "$TEST:$3" in
        remount:*amss20.bin) return 1 ;;
        mismatch:*ko) echo mismatch >"$3" ;;
        esac ;;
    *) return 1 ;;
    esac
    return 0
}
umount() {
    echo "-${1##*/}" >>"$R/log"
    mv "$1.bak" "$1"
}
'''
cases = ('ok', 'ota', 'kernel', 'namespace', 'late', 'active', 'driver_loaded', 'label',
         'stock', 'stock_phy', 'phy', 'amss', 'module', 'race', 'remount', 'mismatch')
for test in cases:
    with TemporaryDirectory() as tmp:
        r = Path(tmp)
        for name in files:
            if name.startswith(prefix):
                (r/name).parent.mkdir(parents=True, exist_ok=True)
                (r/name).write_bytes(files[name])
        (r/'sys/module').mkdir(parents=True)
        (r/'proc/sys/kernel').mkdir(parents=True)
        (r/'proc/sys/kernel/osrelease').write_text(
            'wrong' if test == 'kernel' else '6.1.141-android14-11-o-g41d58e50fc53\n')
        (r/'proc/modules').touch()
        (r/'sys/fs/selinux').mkdir(parents=True)
        (r/'sys/fs/selinux/enforce').write_text('1')
        (r/'log').touch()
        phy = r/'vendor/firmware_mnt/image/kiwi/phy_ucode20.elf'
        paths = [phy, phy.with_name('amss20.bin'), r/'vendor_dlkm/lib/modules/qca_cld3_kiwi_v2.ko']
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'STOCK')
        if test == 'active':
            (r/'sys/module/cnss2').mkdir()
        if test == 'driver_loaded':
            (r/'sys/module/qca_cld3_kiwi_v2').mkdir()
        if test == 'stock':
            paths[1].write_bytes(b'wrong')
        if test == 'stock_phy':
            paths[0].write_bytes(b'wrong')
        if test in ('phy','amss','module'):
            (r/prefix/paths[('phy','amss','module').index(test)].name).write_bytes(b'wrong')
        original = [p.read_bytes() for p in paths]
        result = subprocess.run([root/'out/busybox', 'sh', '-c', fake+body, 'test', '--before-cnss'],
                                env=dict(R=tmp, TEST=test, PATH='/usr/bin:/bin'), text=True, capture_output=True, cwd=r)
        assert (result.returncode == 0) == (test == 'ok'), (test, result)
        count = dict(ok=3, race=1, remount=2, mismatch=3).get(test, 0)
        expected = ['+'+p.name for p in paths[:count]]
        if test != 'ok':
            expected.extend('-'+p.name for p in reversed(paths[:count]))
            assert [p.read_bytes() for p in paths] == original
        else:
            assert all(p.read_bytes() == files[prefix+p.name] for p in paths)
        assert (r/'log').read_text().splitlines() == expected, (test, result.stderr)
print(f'PASS archive integrity and {len(cases)} simulated early-init cases including cold boot, active CNSS, mismatches and rollback')
