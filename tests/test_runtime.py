"""Run the packaged controls in BusyBox with fake Android, module and mount operations."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import os, subprocess, sys, zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from runtime_ksu import build_id
from prepare_wifi_trial import trial_files

os.chdir(Path(__file__).resolve().parents[1])
bb = Path('out/busybox').resolve()
archive = Path('dist/runtime/QuickShare-AirDrop-13R-CPH2645-500-v0.3.1.zip')
with ZipFile(archive) as z:
    assert z.testzip() is None
    files = {n: z.read(n) for n in z.namelist()}
with ZipFile(next(Path('dist').glob('*v0.2.4.zip'))) as old:
    for name in ('boot.sh', 'post-fs-data.sh', 'action.sh', 'webui.sh'):
        assert files[name] == old.read(name)
    assert files['sepolicy.rule'] == old.read('sepolicy.rule') + b'\n' + Path('variants/runtime/tun.rule').read_bytes()
    assert files['cleanup.sh'] == Path('variants/runtime/cleanup.sh').read_bytes()
    assert sha256(old.read('runtime.sha256')).hexdigest().encode() in files['customize.sh']
for name in ('payload.sha256', 'runtime.sha256'):
    manifest = {n: h for h, n in (row.split() for row in files[name].decode().splitlines())}
    excluded = {'payload.sha256'}
    if name == 'runtime.sha256':
        excluded.update(['customize.sh', 'README.md', 'module.prop', 'runtime.sha256'])
    assert set(manifest) == set(files) - excluded
    for n, h in manifest.items():
        assert sha256(files[n]).hexdigest() == h
for path, data in files.items():
    if path.endswith('.sh'):
        subprocess.run([bb, 'ash', '-n'], input=data, check=True)
    assert 'regdb' not in path and 'bdwlan' not in path and 'pre-cnss' not in path
assert not {'service.sh', 'boot-completed.sh', 'post-mount.sh'} & set(files)
assert {p for p in files if p.startswith('firmware/')} == {'firmware/amss20.bin','firmware/phy_ucode20.elf'}
assert zlib.crc32(files['firmware/phy_ucode20.elf']) == 0xe0fa3f9e
for m in ('kiwi_cache', 'qca_cld3_kiwi_v2', 'wonder'):
    path = Path('dist/runtime' if m == 'kiwi_cache' else 'dist/ezjb') / (m + '.ko')
    assert files['kernel/'+path.name] == path.read_bytes()
    assert build_id(path).encode() in files['radio.sh'] + files['target.sh']
print('PASS package manifests, unchanged boot hooks, target module IDs, shell syntax and firmware pair')

rules = [line for line in Path('variants/runtime/tun.rule').read_text().splitlines() if line and not line.startswith('#')]
assert rules == [
    'allow mosey_server tun_device chr_file { open read write ioctl }',
    'allowxperm mosey_server tun_device chr_file ioctl { 0x54ca 0x54d2 }',
    'allow mosey_server mosey_server tun_socket create',
    'allowxperm mosey_server mosey_server udp_socket ioctl { 0x8914 0x8922 0x8924 }',
]
with ZipFile(archive.with_name(archive.name.replace('0.3.1','0.3.0'))) as tested:
    for name in files:
        if name.startswith(('firmware/', 'kernel/')) or name in ('radio.sh','firmware.sh','target.sh'):
            assert tested.read(name) == files[name], name
coarse = files['mosey.sh'].decode().split('    COARSE=',1)[1].split('    for perm in',1)[0]
body = 'data=$1\nCOARSE=' + coarse + 'echo "$COARSE"'
for owner, other in [('false','true'), ('true','false'), ('false','false')]:
    report = ''.join(f'    User {uid}: installed=true\n      runtime permissions:\n'
                     f'        android.permission.ACCESS_COARSE_LOCATION: granted={value}, flags=[]\n'
                     for uid,value in ((0,owner),(10,other)))
    assert subprocess.check_output([bb,'ash','-c',body,'test',report],text=True).strip() == ('yes' if owner=='true' else '')
assert b'ACCESS_COARSE_LOCATION' not in files['mosey.sh'].split(b'request_permissions() {')[1]
assert b'case \'location\':' in files['webroot/app.js'] and b'state=location' in files['status.sh']
print('PASS identical trial radio files, scoped TUN rules and owner-only location check')

def versions(obj, flag):
    lines = subprocess.check_output(['modprobe',flag,str(obj.resolve())], text=True)
    return {sym:crc for crc,sym in (row.split() for row in lines.splitlines())}

expected = {}
for obj in [Path('inputs/stock.ko'),Path('inputs/kiwi-mhi.ko'),*Path('inputs/deps').glob('*.ko')]:
    for flag in ('--show-modversions','--show-exports'):
        if obj.name == "stock.ko" and flag == "--show-exports": continue
        for sym, crc in versions(obj,flag).items():
            assert expected.setdefault(sym,crc) == crc
actual = versions(Path('dist/runtime/kiwi_cache.ko'),'--show-modversions')
providers = dict(row.split() for row in Path('inputs/runtime-exports.txt').read_text().splitlines())
for sym, crc in actual.items():
    assert sym in providers and expected[sym] == crc, sym
print('PASS helper imports and version records against captured phone modules:', len(actual))

# Intercept every Android operation. Test the real bind ownership/rollback code
# with hard links in a temporary directory and markers for read-only remounts.
setup = r'''
M=$1
R=$2
FAIL=$3
FW=$R/amss20.bin
STOCK=$R/stock.ko
'''
mocks = r'''
say() { echo "$*"; }
sleep() { :; }
target() { :; }
healthy() { :; }
launch_server() { :; }
stop_server() { :; }
server_gone() { :; }
start_provider() { [ "$FAIL" != provider ]; }
stop_provider() { :; }
uptime_s() { echo 1; }
preflight() { stock_ready && stock_pair; }
stock_ready() { module_is "$DRIVER" "$STOCK_ID" && wifi_is enabled; }
radio_free() { :; }
platform_ok() { [ "$FAIL" != namespace ]; }
stock_files() { [ "$(cat "$FW")" = stock ]; }
loaded() { [ -s "$R/module.$1" ]; }
module_is() { [ "$(cat "$R/module.$1" 2>/dev/null)" = "$2" ]; }
idle_module() { :; }
wlan_exists() { loaded "$DRIVER"; }
wifi_is() { [ "$(cat "$R/wifi")" = "$1" ]; }
set_wifi() { echo "wifi $1" >> "$R/events"; echo "$1" > "$R/wifi"; }
link_frequency() { echo 5180; }
link_up() { [ "$FAIL" != rejoin ] || module_is "$DRIVER" "$STOCK_ID"; }
scan_once() { :; }
bound() { module_is wonder "$WONDER_ID"; }
chown() { :; }
mock_label() { [ "$FAIL" != label ]; }
mock_ls() { echo 'u:object_r:firmware_file:s0 file'; }
mount_count() {
    if [ "$2" = 1 ]; then [ -f "$1.ro" ]; else [ ! -f "$1.bak" ]; fi
}
mount() {
    case "$2" in
        bind)
            echo "bind ${4##*/}" >> "$R/events"
            if [ "$FAIL" = partial ] && [ "$4" = "$FW" ]; then return 1; fi
            mv "$4" "$4.bak" && ln "$3" "$4" ;;
        remount,bind,ro,nosuid,nodev,noexec)
            if [ "$FAIL" = remount ] && [ "$3" = "$FW" ]; then return 1; fi
            touch "$3.ro" ;;
        *) exit 92 ;;
    esac
}
umount() {
    echo "umount ${1##*/}" >> "$R/events"
    [ "$FAIL" != stuck ] && rm -f "$1.ro" && mv "$1.bak" "$1"
}
mock_remove() {
    echo "remove $1" >> "$R/events"
    rm "$R/module.$1"
}
insert() {
    case "$1" in
        */kiwi_cache.ko)
            echo "cache $2" >> "$R/events"
            [ "$FAIL" != "$2" ] || return 1
            case "$2" in
                mode=1|mode=3) [ "$3" = ddr_bytes=7536640 ] && ! wlan_exists || exit 95 ;;
                *) wlan_exists || exit 96 ;;
            esac
            echo 7536640 > "$R/bytes"
            echo "$CACHE_ID" > "$R/module.kiwi_cache" ;;
        "$STOCK")
            stock_pair || exit 97
            echo stock >> "$R/events"
            echo "$STOCK_ID" > "$R/module.$DRIVER" ;;
        */wonder.ko)
            echo wonder >> "$R/events"
            [ "$FAIL" != wonder ] || return 1
            echo "$WONDER_ID" > "$R/module.wonder" ;;
        */qca_cld3_kiwi_v2.ko)
            donor_pair && [ "$2" = kiwi_rejoin_mhz=5180 ] || exit 98
            echo donor >> "$R/events"
            [ "$FAIL" != driver ] || return 1
            echo N > "$R/fault"
            echo "$PORT_ID" > "$R/module.$DRIVER" ;;
        *) exit 99 ;;
    esac
}
STOCK_PHY_HASH=$(printf stock | sha256sum | cut -d' ' -f1)
'''
def script(name): return files[name].decode()
def mock_radio(payload):
    radio = payload['radio.sh'].decode().replace('. "$M/firmware.sh"',payload['firmware.sh'].decode())
    radio = radio.replace('/system/bin/rmmod','mock_remove').replace('/system/bin/chcon','mock_label')
    radio = radio.replace('/system/bin/ls','mock_ls').replace('/sys/module/kiwi_cache/parameters/ddr_bytes','"$R/bytes"')
    return radio.replace('/sys/module/$DRIVER/parameters/kiwi_wonder_fault','$R/fault')
radio = mock_radio(files)
control = script('control.sh').split('. "$M/radio.sh"\n')[1].split('case "$1" in\n    status)')[0]
control = control.replace('. "$M/cleanup.sh" || exit 1', script('cleanup.sh'))
body = script('target.sh') + setup + radio + control + mocks
body += '''
if [ "$4" = wifi-only ]; then start_radio wifi-only && restore_radio
elif [ "$4" = check-stock ]; then cache_step 0
elif [ "$4" = action ]; then control
else control "$4"; fi
'''
cases = ['success','action','check-stock','wifi-only','namespace','label','partial','remount',
         'driver','mode=0','mode=1','mode=2','mode=3','rejoin','wonder','provider','fault','stuck','missing']
with TemporaryDirectory() as temp:
    m = Path(temp)
    (m/'firmware').mkdir()
    for f in ('amss20.bin','phy_ucode20.elf'):
        (m/'firmware'/f).write_bytes(files['firmware/'+f])
    for fail in cases:
        r = m/fail
        r.mkdir()
        stock = '1baf6ae581cd9c2716cc2b424818b3fa4ed11dbe'
        driver = r/'module.qca_cld3_kiwi_v2'
        driver.write_text(stock)
        (r/'wifi').write_text('enabled')
        (r/'events').touch()
        for f in ('amss20.bin','phy_ucode20.elf'): (r/f).write_text('stock')
        def run(op, rc=0):
            p = subprocess.run([bb,'ash','-c',body,'test',m,r,fail,op],capture_output=True,text=True)
            assert p.returncode == rc, (fail, op, p.returncode, p.stdout, p.stderr, events())
        def events(): return (r/'events').read_text().splitlines()
        if fail in ('wifi-only','check-stock'):
            run(fail)
            assert 'wonder' not in events()
            if fail == 'check-stock': assert events() == ['cache mode=0','remove kiwi_cache']
        elif fail in ('success','action','fault','mode=3','stuck','missing'):
            op = 'action' if fail == 'action' else 'enable'
            if op == 'action':
                run(op)
                assert not events()
            run(op)
            assert events().index('cache mode=1') < events().index('bind phy_ucode20.elf')
            assert events().index('donor') < events().index('cache mode=2') < events().index('wonder')
            before = events()
            if fail == 'fault': (r/'fault').write_text('Y')
            if fail == 'missing': driver.unlink()
            run('disable', int(fail not in ('success','action')))
            if fail in ('fault','missing'): assert events() == before
        else:
            run('enable',1)
        if fail in ('mode=0','namespace','label'):
            assert 'wifi disabled' not in events() and not (r/'firmware').exists()
        if fail in ('mode=1','mode=2','mode=3','driver','fault','missing','stuck'):
            assert (r/'reboot').exists() and 'stock' not in events(), (fail,events())
            if fail == 'mode=2': assert 'wonder' not in events()
        else:
            assert not (r/'reboot').exists() and not (r/'session').exists(), (fail,events())
            assert driver.read_text().strip() == stock and (r/'wifi').read_text().strip() == 'enabled'
            for f in ('amss20.bin','phy_ucode20.elf'): assert (r/f).read_text() == 'stock'
            if 'donor' in events():
                assert events().index('cache mode=3') < events().index('umount amss20.bin') < events().index('stock')
                assert events()[-2:] == ['cache mode=0','remove kiwi_cache']
print('PASS',len(cases),'BusyBox simulations including Action, WebUI, verification, rollback and fault lockout')

trial = trial_files()
with TemporaryDirectory() as tmp:
    directory = Path(tmp)
    for name, data in trial.items():
        (directory/name).parent.mkdir(parents=True, exist_ok=True)
        (directory/name).write_bytes(data)
    entry = trial['validate.sh'].decode()
    entry = entry.replace('. ./target.sh || exit 1', '. ./target.sh || exit 1\n' + setup)
    entry = entry.replace('/dev/kiwi-trial.??????', str(directory))
    entry = entry.replace('. "$M/radio.sh"', mock_radio(trial) + mocks + '''
prop() { case "$1" in sys.boot_completed) echo 1 ;; sys.user.0.ce_available) echo true ;; esac; }
set -- "$4"
''')
    for failure in ('ok','partial','mode=2','reboot','tampered'):
        r = directory/failure
        r.mkdir()
        (r/'module.qca_cld3_kiwi_v2').write_text(stock)
        (r/'wifi').write_text('enabled')
        (r/'events').touch()
        for f in ('amss20.bin','phy_ucode20.elf'): (r/f).write_text('stock')
        if failure == 'reboot': (r/'reboot').touch()
        if failure == 'tampered': (directory/'kernel/kiwi_cache.ko').write_bytes(b'wrong')
        result = subprocess.run([bb,'ash','-c',entry,'test',directory,r,failure,'wifi-round-trip'],
                                cwd=directory,text=True,capture_output=True)
        trace = (r/'events').read_text().splitlines()
        assert (result.returncode == 0) == (failure == 'ok'), (failure,result.stdout,result.stderr,trace)
        assert 'wonder' not in trace
        if failure in ('reboot','tampered'):
            assert trace == []
        elif failure == 'mode=2':
            assert (r/'reboot').exists() and 'stock' not in trace
        else:
            assert ('donor' in trace) == (failure == 'ok') and 'stock' in trace
            assert not (r/'session').exists() and (r/'wifi').read_text().strip() == 'enabled'
            assert (r/'module.qca_cld3_kiwi_v2').read_text().strip() == stock
print('PASS isolated Wi-Fi trial, partial bind rollback, failed verification, reboot marker and tamper checks')

idle = trial_files(wonder_idle=True)
assert set(idle) == set(trial) | {'kernel/wonder.ko'}
assert idle['radio.sh'] == files['radio.sh'] and idle['kernel/wonder.ko'] == files['kernel/wonder.ko']
with TemporaryDirectory() as tmp:
    directory = Path(tmp)
    for name, data in idle.items():
        (directory/name).parent.mkdir(parents=True, exist_ok=True)
        (directory/name).write_bytes(data)
    entry = idle['validate.sh'].decode().replace('. ./target.sh || exit 1', '. ./target.sh || exit 1\n' + setup)
    entry = entry.replace('/dev/kiwi-trial.??????', str(directory))
    entry = entry.replace('/system/bin/service check', 'mock_service').replace('/sys/class/net/wonder', '$R/wonder')
    entry = entry.replace('. "$M/radio.sh"', mock_radio(idle) + mocks + '''
prop() { case "$1" in sys.boot_completed) echo 1 ;; sys.user.0.ce_available) echo true ;; esac; }
pidof() { return 1; }
mock_service() { [ "$FAIL" = active ] || echo "Service $SVC: not found"; }
bound() { [ "$FAIL" != unbound ] && module_is wonder "$WONDER_ID"; }
sleep() {
    if [ "$1" = 10 ]; then
        echo idle >> "$R/events"
        if [ "$FAIL" = fault ]; then echo Y > "$R/fault"; fi
    fi
}
set -- "$4"
''')
    for failure in ('ok','active','unbound','fault','wrong-command'):
        r = directory/failure
        r.mkdir()
        (r/'module.qca_cld3_kiwi_v2').write_text(stock)
        (r/'wifi').write_text('enabled')
        (r/'events').touch()
        for f in ('amss20.bin','phy_ucode20.elf'): (r/f).write_text('stock')
        command = 'wifi-round-trip' if failure == 'wrong-command' else 'wonder-idle'
        result = subprocess.run([bb,'ash','-c',entry,'test',directory,r,failure,command],
                                cwd=directory,text=True,capture_output=True)
        trace = (r/'events').read_text().splitlines()
        assert (result.returncode == 0) == (failure == 'ok'), (failure,result.stdout,result.stderr,trace)
        if failure in ('active','wrong-command'):
            assert not trace
        elif failure == 'fault':
            assert (r/'reboot').exists() and trace[-1] == 'idle' and 'remove wonder' not in trace
        else:
            assert trace.count('idle') == (12 if failure == 'ok' else 0)
            assert result.stdout.count('Wonder bound, idle') == (13 if failure == 'ok' else 0)
            assert trace.index('wonder') < trace.index('remove wonder') < trace.index('cache mode=3') < trace.index('stock')
            assert not (r/'session').exists() and not (r/'reboot').exists()
            assert (r/'module.qca_cld3_kiwi_v2').read_text().strip() == stock
print('PASS Wonder idle trial, sharing refusal, failed binding rollback, fault lockout and command restriction')

with TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    src = Path('kernel/cache/kiwi_cache.c').read_text()
    logic = src[src.index('static unsigned int mode;'):src.index('static int __init kiwi_cache_init')]
    (tmp/'cache_logic.h').write_text(logic)
    cnss = Path('source/vendor/vendor/qcom/opensource/wlan/platform/cnss2')
    header = (cnss/'main.h').read_text()
    start = header.index('enum cnss_driver_state {')
    (tmp/'states.h').write_text(header[start:header.index('};',start)+2])
    # Exercise the OnePlus QMI update and allocator, with no real DMA.
    qmi = (cnss/'qmi.c').read_text()
    start = qmi.index('plat_priv->fw_mem_seg_len = ind_msg->mem_seg_len;')
    (tmp/'request.h').write_text(qmi[start:qmi.index('cnss_driver_event_post(', start)])
    pci = (cnss/'pci.c').read_text()
    start = pci.index('int cnss_pci_alloc_fw_mem(')
    (tmp/'allocator.h').write_text(pci[start:pci.index('\n}', start)+2])
    subprocess.run(['clang','-Wall','-Wextra','-Werror','-I',tmp,'tests/test_kiwi_cache.c','-o',tmp/'test'],check=True)
    subprocess.run([tmp/'test'],check=True)
