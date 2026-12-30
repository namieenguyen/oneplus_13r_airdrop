"""Exercise the actual idle gate and cleanup with fake sysfs and Android utilities."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

root = Path(__file__).resolve().parents[1]
cleanup = (root/'variants/runtime/cleanup.sh').read_text().replace('/sys/class/', '$R/class/').replace('/system/bin/', 'mock_')
body = cleanup + r'''
R=$1
fail=$2
say() { :; }
radio_safe() { [ ! -e "$R/fault" ]; }
module_is() { [ "$fail" != wrong_driver ]; }
idle_module() { [ "$fail" != busy ]; }
COMP=com.google.android.mosey/.ExternalSharingService
SVC=mock
healthy() { :; }
pidof() { [ "$fail" = restarting ]; }
provider_up() { SEND_STATE=idle; case "$fail" in absent|dead|restarting|running|timeout) return 1 ;; esac; }
mock_dumpsys() {
    if [ "$3" = "$SVC" ]; then
        [ "$fail" = running ] || echo 'Mosey is not running'
        return 0
    fi
    case "$fail" in
        dead|running|restarting) echo "SERVICE $COMP 8838bf0 pid=(not running)"; return 0 ;;
        timeout) return 1 ;;
    esac
    echo '## SendProvider State Dump ##'
    if [ "$fail" = sending ]; then echo 'State: DISCOVERING'; else echo 'State: IDLE'; fi
    [ "$fail" != unknown ] || return 0
    if [ "$fail" = receiving ]; then echo 'Receive provider transferring: true'
    else echo 'Receive provider transferring: false'; fi
    if [ "$fail" = duplicate ]; then echo 'Receive provider transferring: false'; fi
}
stop_provider() { echo provider; }
stop_server() { echo server; [ "$fail" != server ]; }
server_gone() { :; }
require_reboot() { echo reboot; return 1; }
wait_for() { shift; "$@"; }
mock_ip() {
    [ "$*" = "link set dev wonder0 down" ] || exit 90
    echo down
    [ "$fail" = stuck ] || rmdir "$R/class/net/wondertap0"
    [ "$fail" = still_up ] || echo 0x1002 > "$R/class/net/wonder0/flags"
    if [ "$fail" = fault ]; then touch "$R/fault"; fi
}
mock_iw() {
    [ "$*" = "dev wonder0 del" ] || exit 91
    echo delete
    mv "$R/class/net/wonder0" "$R/removed"
}
stop_sharing
'''
cases = ('ok','absent','sending','receiving','unknown','wrong_driver','foreign','busy','server',
         'stuck','still_up','fault','transition','duplicate','early','dead','restarting','running','timeout')
for case in cases:
    with TemporaryDirectory() as tmp:
        r = Path(tmp)
        for mark in ('session','donor','wonder'): (r/mark).touch()
        if case == 'transition': (r/case).touch()
        phy = r/'class/ieee80211/wonder'
        phy.mkdir(parents=True)
        dev = r/'class/net/wonder0'
        dev.mkdir(parents=True)
        (r/'class/net/wondertap0').mkdir()
        (dev/'phy80211').symlink_to(phy if case != 'foreign' else r)
        (dev/'type').write_text('803')
        (dev/'flags').write_text('0x1003')
        if case in ('early','dead','restarting','running','timeout'):
            (r/'provider').touch()
            (r/'provider_ready').touch()
            (r/'class/net').rename(r/'hidden')
        result = subprocess.run([root/'out/busybox','ash','-c',body,'test',r,'sending' if case=='early' else case],
                                capture_output=True,text=True)
        trace = result.stdout.split()
        assert result.returncode == int(case not in ('ok','dead')), (case,result)
        if case == 'ok': assert trace == ['provider','server','down','delete']
        elif case == 'dead': assert trace == ['provider','server']
        elif case in ('busy','server'): assert trace == ['provider','server','reboot']
        elif case in ('stuck','still_up','fault'): assert trace == ['provider','server','down','reboot']
        elif case == 'transition': assert trace == ['reboot']
        else: assert trace == [], (case,trace)
print('PASS',len(cases),'idle, ownership, transfer, module, interface and failure checks')
