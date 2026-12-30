"""Local BusyBox ash simulations. The mocks use only temporary files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import hashlib, os, subprocess, xml.etree.ElementTree as ET
os.chdir(Path(__file__).resolve().parents[1])
bb=Path('out/busybox').resolve()
version=next(line.split('=',1)[1] for line in Path('variants/ksu/module.prop').read_text().splitlines() if line.startswith('version='))
archive=Path(f'dist/QuickShare-AirDrop-13R-CPH2645-500-v{version}.zip')
def ash(body,*args,expected=0):
    p=subprocess.run([bb,'ash','-c',body,'test',*args],text=True,capture_output=True)
    if p.returncode!=expected:
        raise RuntimeError(f'{args} rc={p.returncode}\n{p.stdout}{p.stderr}')
    return p.stdout

def check_integrity():
    with ZipFile(archive) as z:
        assert z.testzip() is None
        digests={name:digest for digest,name in (line.split() for line in z.read('payload.sha256').decode().splitlines())}
        assert set(digests)==set(z.namelist())-{'payload.sha256'}
        for path,digest in digests.items():
            assert hashlib.sha256(z.read(path)).hexdigest()==digest
            if path.endswith('.sh'):
                assert z.read(path)==(Path('variants/ksu')/path).read_bytes()
                assert (z.getinfo(path).external_attr>>16)&0o111
                subprocess.run([bb,'ash','-n','variants/ksu/'+path],check=True)
        for name in ['index.html','style.css','app.js']:
            assert z.read('webroot/'+name)==(Path('variants/ksu/webroot')/name).read_bytes()
        assert len([p for p in digests if p.endswith('.ko')])==2
        assert not any('firmware' in p or p.endswith('.apk') or 'peach' in p for p in digests)
        assert not any(p in digests for p in ('service.sh','boot-completed.sh','post-mount.sh'))
        for f in ('post-fs-data.sh','boot.sh','target.sh','customize.sh','uninstall.sh'):
            assert not any(s in z.read(f) for s in (b'rmmod',b'insmod',b'set-wifi-enabled',b'control.sh'))
        assert b'permissive' not in z.read('sepolicy.rule')
        print('PASS ZIP integrity, hashes, BusyBox shell syntax, executable modes and boot hook isolation')

def fixture(tmp):
    out=tmp/'app.xml'
    ash('. variants/ksu/target.sh; edit_filter inputs/app_v2.xml "$1"',out)
    old=ET.parse('inputs/app_v2.xml').getroot()
    edited=ET.parse(out).getroot()
    node=old.find("disable[@pkg='com.google.android.mosey']")
    node.tag='enable'
    assert ET.tostring(old)==ET.tostring(edited)
    ash('. variants/ksu/target.sh; edit_filter "$1" "$2"',out,tmp/'other',expected=1)
    print('PASS only the Mosey filter changes, existing or altered override rejected')
    target=Path('variants/ksu/target.sh').read_text().replace('/proc/sys/kernel/osrelease',str(tmp/'rel')).replace('/sys/fs/selinux/enforce',str(tmp/'enforce'))
    (tmp/'rel').write_text(Path('inputs/phone.txt').read_text().splitlines()[0])
    (tmp/'enforce').write_text('1')
    fn=target+"""
prop() {
    case "$1" in
      ro.product.model) echo CPH2645;; ro.product.device) echo OP5D3BL1;;
      ro.product.cpu.abi) echo arm64-v8a;; ro.build.version.sdk) echo 36;;
      ro.build.display.id) echo "$BUILD";;
    esac
}
BUILD='CPH2645_16.0.10.500(EX01)'
target || exit 2
BUILD='CPH2645_16.0.10.501(EX01)'
! target || exit 3
"""
    ash(fn)
    print('PASS exact build accepted, different OTA rejected')
    (tmp/'module/qca_cld3_kiwi_v2/notes').mkdir(parents=True)
    (tmp/'module/qca_cld3_kiwi_v2/initstate').write_text('live\n')
    note=tmp/'module/qca_cld3_kiwi_v2/notes/.note.gnu.build-id'
    note.write_bytes(bytes(16)+bytes.fromhex('1baf6ae581cd9c2716cc2b424818b3fa4ed11dbe'))
    ash('. variants/ksu/target.sh\n'+Path('variants/ksu/radio.sh').read_text().replace('/sys/module/',str(tmp)+'/module/')+
        '\nmodule_is "$DRIVER" "$STOCK_ID" && ! module_is "$DRIVER" "$PORT_ID"')
    print('PASS build ID reader distinguishes stock from port')

def installer(tmp):
    with ZipFile(archive) as z:
        install=tmp/'install'
        z.extractall(install)
    mock="""
MODPATH=$1
KSU=true
abort() { echo "$*"; exit 1; }
ui_print() { echo "$*"; }
set_perm_recursive() { :; }
set_perm() { :; }
"""
    shell=(install/'customize.sh').read_text().replace('/data/adb/ksu/bin/busybox',str(bb))
    shell=shell.replace('. "$MODPATH/target.sh"', """
. "$MODPATH/target.sh"
target() { :; }
stock_files() { :; }
R="$MODPATH/mock"
FILTER=inputs/app_v2.xml
SERVER=/test/mosey_server
LIB=/test/lib.so
VINTF=/test/manifest.xml
""")
    ash(mock+shell,install)
    live=tmp/'v010'
    with ZipFile(str(archive).replace(version,'0.1.0')) as old: old.extractall(live)
    update=shell.replace('FILTER=inputs/app_v2.xml', 'M=$2; R=$3; FILTER=$R/app_v2.xml').replace('SERVER=/test/mosey_server','').replace('LIB=/test/lib.so','').replace('VINTF=/test/manifest.xml','')
    update=update.replace('cmp -s "$f"','cmp -s "$M/system$f"').replace('cmp -s "$SERVER"', 'cmp -s "$M/system$SERVER"')
    state=tmp/'running'
    state.mkdir()
    ash('. variants/ksu/target.sh; edit_filter inputs/app_v2.xml "$1/app_v2.xml"',state)
    assert "Verified v0.1.0" in ash(mock+update,install,live,state)
    (live/'runtime.sha256').write_text('unverified')
    assert "Cannot verify" in ash(mock+update,install,live,state,expected=1)
    live=tmp/'v011'
    with ZipFile(str(archive).replace(version,'0.1.1')) as old: old.extractall(live)
    assert "Verified v0.1.1" in ash(mock+update,install,live,state)
    (live/'server/mosey_server').write_bytes(b'corrupt')
    assert "Cannot verify" in ash(mock+update,install,live,state,expected=1)
    live=tmp/'v012'
    with ZipFile(str(archive).replace(version,'0.1.2')) as old: old.extractall(live)
    (live/'system/system_ext').rename(live/'system_ext')
    (live/'system/system_ext').symlink_to('../system_ext')
    assert "Verified v0.1.2" in ash(mock+update,install,live,state)
    (state/'session').touch()
    assert "End the running test" in ash(mock+update,install,live,state,expected=1)
    live=tmp/'v013'
    with ZipFile(str(archive).replace(version,'0.1.3')) as old: old.extractall(live)
    staged=update.replace('/data/adb/modules_update/kiwi_mosey_13r', str(install))
    assert 'End the running test' in ash(mock+update,install,live,state,expected=1)
    assert 'Staging only' in ash(mock+staged,install,live,state)
    assert (state/'session').exists()
    (state/'session').unlink()
    assert 'Verified v0.1.3' in ash(mock+update,install,live,state)
    live=tmp/'v020'
    with ZipFile(str(archive).replace(version,'0.2.0')) as old: old.extractall(live)
    assert 'Verified v0.2.0' in ash(mock+update,install,live,state)
    (state/'session').touch()
    assert 'End the running test' in ash(mock+update,install,live,state,expected=1)
    assert 'Staging only' in ash(mock+staged,install,live,state)
    (live/'webroot/app.js').write_bytes(b'changed')
    assert 'Cannot verify' in ash(mock+staged,install,live,state,expected=1)
    (state/'session').unlink()
    live=tmp/'v021'
    with ZipFile(str(archive).replace(version,'0.2.1')) as old: old.extractall(live)
    assert 'Verified v0.2.1' in ash(mock+update,install,live,state)
    (state/'session').touch()
    assert 'End the running test' in ash(mock+staged,install,live,state,expected=1)
    (state/'session').unlink()
    live=tmp/'v022'
    with ZipFile(str(archive).replace(version,'0.2.2')) as old: old.extractall(live)
    assert 'Verified v0.2.2' in ash(mock+update,install,live,state)
    (state/'session').touch()
    assert 'End the running test' in ash(mock+staged,install,live,state,expected=1)
    (state/'session').unlink()
    live=tmp/'v023'
    with ZipFile(str(archive).replace(version,'0.2.3')) as old: old.extractall(live)
    assert 'Verified v0.2.3' in ash(mock+update,install,live,state)
    (state/'session').touch()
    assert 'End the running test' in ash(mock+staged,install,live,state,expected=1)
    (state/'session').unlink()
    print('PASS verified upgrades through v0.2.3, separate staging and tamper checks')
    ko=install/'kernel/wonder.ko'
    saved=ko.read_bytes()
    ko.write_bytes(b'changed')
    assert 'Invalid payload' in ash(mock+shell,install,expected=1)
    ko.write_bytes(saved)
    for name in ('customize.sh','README.md'):
        (install/name).unlink()
    (install/'system/system_ext').rename(install/'system_ext')
    (install/'system/system_ext').symlink_to('../system_ext')
    runtime_check='cd "$1" && "$2" sha256sum -c runtime.sha256'
    ash(runtime_check,install,bb)
    print('PASS runtime checks after KernelSU file cleanup and system_ext relocation')
    (install/'kernel/wonder.ko').write_bytes(b'changed')
    ash(runtime_check,install,bb,expected=1)
    print('PASS simulated KernelSU extraction and installer, corrupt payload rejected')
    proc=tmp/'proc'
    pid=proc/'1234'
    (pid/'attr').mkdir(parents=True)
    (tmp/'pid').write_text('1234 2211\n')
    (pid/'stat').write_text('1234 (mosey_server) S '+'0 '*18+'2211\n')
    (pid/'attr/current').write_bytes(b'u:r:mosey_server:s0\0')
    (pid/'exe').symlink_to(install/'server/mosey_server')
    status="Uid: 1000 1000 1000 1000\nGid: 1000 1000 1000 1000\nGroups: 3003\n"
    status+=''.join(f'Cap{cap}: 0000000000003000\n' for cap in ['Eff','Inh','Bnd','Prm','Amb'])
    (pid/'status').write_text(status)
    test='. variants/ksu/target.sh\n'+Path('variants/ksu/mosey.sh').read_text().replace('/proc/',str(proc)+'/')+"""
R=$1
M=$1/install
SERVER=$M/system/system_ext/bin/mosey_server
registered() { :; }
healthy
"""
    ash(test,tmp)
    (pid/'status').write_text(status.replace('1000','0'))
    ash(test,tmp,expected=1)
    (pid/'status').write_text(status.replace('3000','3001'))
    ash(test,tmp,expected=1)
    (pid/'status').write_text(status)
    (tmp/'pid').write_text('1234 2222\n')
    ash(test,tmp,expected=1)
    print('PASS simulated server identity check rejects root, extra capabilities and recycled PID')

def permission_flow():
    controller=Path('variants/ksu/control.sh').read_text().split('say() {',1)[1].split('[ -d "$R" ] ||')[0]
    service=Path('variants/ksu/mosey.sh').read_text().replace('/system/bin/pm ','mock_pm ').replace('/system/bin/dumpsys package','mock_data')
    body='. variants/ksu/target.sh\n'+service+'\nsay() {'+controller+"""
R=$1
M=$R
NOW=$2
mode=$3
radio_safe() { :; }
target() { :; }
uptime_s() { echo "$NOW"; }
preflight() { package_ready; }
mock_pm() {
    if [ "$1" = path ]; then echo "package:$APK"; return; fi
    [ "$1 $2 $3 $4" = "grant --user 0 $PKG" ] || exit 12
    echo "$5" >> "$R/requests"
    [ "$mode" = refuse ] || touch "$R/$5"
}
mock_data() {
    echo '    privateFlags=[ PRIVILEGED SYSTEM_EXT ]'
    for name in NETWORK_FACTORY NEARBY_WIFI_DEVICES BLUETOOTH_SCAN BLUETOOTH_ADVERTISE; do
        echo "      android.permission.$name"
    done
    echo '    install permissions:'
    echo '      android.permission.MANAGE_WIFI_INTERFACES: granted=true'
    if [ -f "$R/android.permission.NETWORK_FACTORY" ]; then echo '      android.permission.NETWORK_FACTORY: granted=true'; fi
    echo '    User 0: installed=true hidden=false enabled=0'
    echo '      runtime permissions:'
    for name in NEARBY_WIFI_DEVICES BLUETOOTH_SCAN BLUETOOTH_ADVERTISE; do
        ok=false
        [ ! -f "$R/android.permission.$name" ] || ok=true
        echo "        android.permission.$name: granted=$ok, flags=[ $mode ]"
    done
    echo '    User 10: installed=true enabled=0'
    echo '      runtime permissions:'
    echo '        android.permission.BLUETOOTH_SCAN: granted=true'
}
launch_server() { :; }
stop_server() { :; }
stop_provider() { :; }
restore_radio() { :; }
start_radio() { touch "$R/unsafe"; return 1; }
control
"""
    with TemporaryDirectory() as name:
        d=Path(name)
        web=body.rsplit('\ncontrol\n',1)[0]+'\ncontrol "$4"'
        def request(verb,rc=0): return ash(web,d,'1','ok',verb,expected=rc)
        assert 'Permissions required' in request('enable',1)
        assert 'Permission list changed' in request('grant-7',1)
        assert not (d/'requests').exists()
        assert 'Permissions verified' in request('grant-15')
        assert not (d/'unsafe').exists() and not (d/'session').exists()
        print('PASS exact WebUI permission confirmation and no implicit session start')
    for scenario in ['ok','refuse','changed','USER_SET']:
        with TemporaryDirectory() as name:
            d=Path(name)
            def press(t,mode='ok',rc=0): return ash(body,d,str(t),mode,expected=rc)
            if scenario=='USER_SET':
                press(10,scenario,1)
            else:
                assert 'Stock Mosey lacks NETWORK_FACTORY NEARBY_WIFI_DEVICES BLUETOOTH_SCAN BLUETOOTH_ADVERTISE' in press(10)
                assert 'Stock Mosey lacks' in press(71)
                assert not (d/'requests').exists() and not (d/'arm').exists()
                if scenario=='changed': (d/'android.permission.BLUETOOTH_SCAN').touch()
                msg=press(72,scenario,0 if scenario=='ok' else 1)
                if scenario=='ok':
                    assert 'Permissions verified' in msg
                    assert len((d/'requests').read_text().splitlines())==4
                    assert not (d/'arm').exists()
                    assert 'Preflight passed' in press(73)
                elif scenario=='refuse':
                    assert 'did not grant NETWORK_FACTORY' in msg
                    assert (d/'requests').read_text().splitlines()==['android.permission.NETWORK_FACTORY']
            if scenario in ('changed','USER_SET'): assert not (d/'requests').exists()
            assert not (d/'unsafe').exists()
    print('PASS simulated permission consent, expiry, denial, changed permissions and separation from Wi-Fi confirmation')

def simulate():
    controller=Path('variants/ksu/control.sh').read_text().split('say() {',1)[1].split('[ -d "$R" ] ||')[0]
    radio=Path('variants/ksu/radio.sh').read_text().replace('/system/bin/rmmod','mock_remove').replace('/sys/module/$DRIVER/parameters/kiwi_wonder_fault','$R/fault')
    body='. variants/ksu/target.sh\n'+radio+'\nsay() {'+controller+"""
R=$1
M=$R
FAIL=$2
NOW=$3
sleep() { :; }
uptime_s() { echo "$NOW"; }
target() { [ "$FAIL" != target ]; }
stock_files() { :; }
preflight() { [ "$FAIL" != app ] && stock_ready; }
stock_ready() { module_is "$DRIVER" "$STOCK_ID" && wifi_is enabled; }
launch_server() { [ "$FAIL" != binder ] && touch "$R/server"; }
healthy() { [ -f "$R/server" ]; }
stop_server() { [ "$FAIL" != stale_binder ] && rm -f "$R/server"; }
stop_provider() { :; }
start_provider() { [ "$FAIL" != provider ]; }
loaded() { [ -s "$R/$1" ]; }
module_is() { [ "$(cat "$R/$1" 2>/dev/null)" = "$2" ]; }
idle_module() { [ "$FAIL" != busy ]; }
mock_remove() { echo "remove $1" >> "$R/events"; rm -f "$R/$1"; }
insert() {
    echo "insert $1" >> "$R/events"
    echo "$*" >> "$R/args"
    case "$1" in
      "$STOCK") echo "$STOCK_ID" > "$R/$DRIVER";;
      */wonder.ko) [ "$FAIL" != wonder ] && echo "$WONDER_ID" > "$R/wonder_module";;
      *) echo N > "$R/fault"; [ "$FAIL" != driver ] && echo "$PORT_ID" > "$R/$DRIVER";;
    esac
}
wifi_is() { [ "$(cat "$R/wifi")" = "$1" ]; }
link_frequency() { echo "${TEST_FREQ:-5180}"; }
link_up() {
    [ "$FAIL" != no_network ] || return 1
    module_is "$DRIVER" "$STOCK_ID" && return 0
    case "$FAIL" in
        no_rejoin) return 1 ;;
        rescan) [ -f "$R/scan" ] ;;
        *) return 0 ;;
    esac
}
scan_once() { touch "$R/scan"; }
set_wifi() { echo "wifi $1" >> "$R/events"; echo "$1" > "$R/wifi"; }
radio_free() { :; }
wlan_exists() { [ "$FAIL" != wlan ] || module_is "$DRIVER" "$STOCK_ID"; }
bound() { [ "$FAIL" != bind ] && module_is wonder "$WONDER_ID"; }
control
"""
    body=body.replace('"$R/$1"','"$R/module_$1"').replace('"$R/$DRIVER"','"$R/module_$DRIVER"').replace('"$R/wonder_module"','"$R/module_wonder"')
    with TemporaryDirectory() as name:
        d=Path(name)
        stock='1baf6ae581cd9c2716cc2b424818b3fa4ed11dbe'
        driver=d/'module_qca_cld3_kiwi_v2'
        driver.write_text(stock)
        (d/'wifi').write_text('enabled')
        (d/'events').touch()
        web=body.rsplit('\ncontrol\n',1)[0]+'\ncontrol "$4"'
        def run(verb,rc=0,fail='ok'): return ash(web,d,fail,'1',verb,expected=rc)
        run('disable')
        run('arbitrary',2)
        assert not (d/'events').read_text()
        run('enable',1,'bind')
        assert driver.read_text().strip()==stock and not (d/'session').exists()
        assert 'did not reconnect' in run('enable',1,'no_rejoin')
        assert driver.read_text().strip()==stock and not (d/'session').exists()
        assert not (d/'had_link').exists() and (d/'scan').exists()
        (d/'scan').unlink()
        run('enable',0,'no_network')
        assert not (d/'had_link').exists() and not (d/'scan').exists()
        assert 'kiwi_rejoin_mhz' not in (d/'args').read_text().splitlines()[-2]
        run('disable')
        run('enable',0,'rescan')
        assert (d/'scan').exists() and (d/'had_link').exists()
        assert (d/'args').read_text().splitlines()[-2].endswith('.ko kiwi_rejoin_mhz=5180')
        run('disable')
        assert (d/'args').read_text().splitlines()[-1].endswith('.ko')
        for freq in ['2412','5955','5180 bad']:
            ash('TEST_FREQ="'+freq+'"\n'+web,d,'ok','1','enable')
            assert 'kiwi_rejoin_mhz' not in (d/'args').read_text().splitlines()[-2]
            run('disable')
        print('PASS only previous 5 GHz channel passed to port, no stock or unrelated band overrides')
        print('PASS lost link rollback, one rescan and initially unassociated Wi-Fi')
        run('enable')
        events=(d/'events').read_text()
        assert (d/'session').exists() and (d/'module_wonder').exists()
        run('enable',1)
        run('grant-15',1)
        assert (d/'events').read_text()==events
        run('disable')
        events=(d/'events').read_text()
        run('disable')
        assert (d/'events').read_text()==events and driver.read_text().strip()==stock
        assert not (d/'session').exists() and not (d/'arm').exists()
        print('PASS explicit WebUI enable/disable, no repeated toggles, stale request denial and binding rollback')
        run('enable')
        events=(d/'events').read_text()
        test=web.rsplit('control "$4"',1)[0]+'''
. variants/ksu/status.sh
bound() { exit 81; }
healthy() { exit 82; }
provider_up() { exit 83; }
wifi_is() { exit 84; }
radio_free() { exit 85; }
snapshot
! restore_radio && ! remove_known wonder "$WONDER_ID"
'''
        (d/'module.prop').write_text('version='+version+'\n')
        for fault in [None, 'invalid', 'Y']:
            if fault is None: (d/'fault').unlink()
            else: (d/'fault').write_text(fault)
            assert 'state=reboot' in ash(test,d,'ok','1')
            assert (d/'events').read_text()==events
        for verb in ['disable','action','enable','grant-1']:
            assert 'Reboot' in run(verb,1)
        assert (d/'server').exists() and (d/'session').exists()
        assert (d/'events').read_text()==events
        (d/'fault').write_text('N')
        assert 'Reboot' in run('disable',1)
        (d/'reboot').unlink()
        assert 'Reboot' in run('disable',1,'stale_binder')
        assert (d/'reboot').exists() and (d/'events').read_text()==events
        print('PASS failed, missing or unreadable radio state and stale Binder block live recovery')
    for fail in ['target','app','binder','busy','driver','wlan','wonder','bind','provider','success','foreign']:
        with TemporaryDirectory() as name:
            d=Path(name)
            stock='1baf6ae581cd9c2716cc2b424818b3fa4ed11dbe'
            driver=d/'module_qca_cld3_kiwi_v2'
            driver.write_text(stock)
            (d/'wifi').write_text('enabled')
            (d/'events').touch()
            def press(fail,now,rc=0): return ash(body,d,fail,str(now),expected=rc)
            if fail in ('target','app','binder'):
                press(fail,10,1)
                assert not (d/'events').read_text() and not (d/'arm').exists()
            else:
                press('ok',10)
                press('ok',71)
                assert (d/'arm').exists() and not (d/'server').exists() and not (d/'events').read_text()
                if fail in ('success','foreign'):
                    press('ok',72)
                    assert (d/'module_wonder').exists() and (d/'session').exists() and (d/'server').exists()
                    if fail=='foreign':
                        driver.write_text('unexpected')
                        events=(d/'events').read_text()
                        assert 'Reboot' in press('ok',73,1) and driver.read_text()=='unexpected'
                        assert (d/'events').read_text()==events
                        print('PASS recovery refuses unknown loaded driver')
                        continue
                    press('ok',73)
                else:
                    press(fail,72,1)
            assert driver.read_text().strip()==stock and (d/'wifi').read_text().strip()=='enabled',fail
            assert not any((d/p).exists() for p in ['module_wonder','session','server','radio']),fail
            print('PASS simulated',fail)
    print('PASS preflight and expired confirmation leave the radio untouched')
check_integrity()
with TemporaryDirectory() as name:
    fixture(Path(name))
    installer(Path(name))
permission_flow()
simulate()
print('No Android commands, kernel operations or transfers were run by these tests.')
