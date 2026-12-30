"""Exercise the phone's live and stale ActivityManager output in local BusyBox."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
mosey = (root/'variants/ksu/mosey.sh').read_text().replace('/system/bin/', 'mock_').replace('/proc/', '$R/proc/')
body = '. variants/ksu/target.sh\n' + mosey + r'''
R=$1
M=$R
. variants/ksu/status.sh
target() { :; }
radio_safe() { :; }
module_is() { [ "$2" = "$PORT_ID" ] || [ "$2" = "$WONDER_ID" ]; }
bound() { :; }
wifi_is() { [ "$1" = enabled ]; }
package_ready() { :; }
permission_mask() { echo 0; }
say() { echo "$*"; }
healthy() { pid=100; stamp=222; }
start_renewal() { echo '100 222' > "$R/renew"; }
wait_for() { shift; "$@"; }
mock_dumpsys() {
    case "$*" in
        "activity services $PKG") echo "* ServiceRecord{b7d7117 u0 $COMP c:com.android.shell}"; echo app=null ;;
        "-t 3 activity service $COMP") cat "$R/service" ;;
        *) return 1 ;;
    esac
}
mock_cmd() {
    [ "$*" = "deviceidle tempwhitelist -u 0 -d 120000 $PKG" ] || return 1
    echo exempt >> "$R/requests"
    [ ! -f "$R/denied" ]
}
mock_am() {
    echo "$*" >> "$R/requests"
    if [ -f "$R/error" ]; then
        echo "Error: app is in background uid null" >&2
        return 0
    fi
    if [ "$1" = startservice ]; then cp "$R/live" "$R/service"; fi
}
shift
"$@"
'''
with TemporaryDirectory() as tmp:
    d = Path(tmp)
    def run(verb, ok, *args):
        p = subprocess.run([root/'out/busybox','ash','-c',body,'ash',tmp,verb,*args],
                           cwd=root,capture_output=True,text=True)
        assert p.returncode == (0 if ok else 1), (verb, p.returncode, p.stdout, p.stderr)
        return p.stdout
    comp = 'com.google.android.mosey/.ExternalSharingService'
    live = f'SERVICE {comp} b7d7117 pid=11931 user=0\n  Client:\n    ExternalSharingService state:\n    ## SendProvider State Dump ##\n    State: IDLE\n'
    stale = f'SERVICE {comp} b7d7117 pid=(not running)\n'
    service = d/'service'
    service.write_text(stale)
    run('provider_up',False)
    (d/'live').write_text(live)
    service.write_text(live)
    run('provider_up',False)
    proc = d/'proc/11931'
    proc.mkdir(parents=True)
    (proc/'cmdline').write_bytes(b'other.application\0')
    run('provider_up',False)
    (proc/'cmdline').write_bytes(b'com.google.android.mosey\0\0')
    for invalid in [live.replace('user=0','user=10'), live.replace(comp,comp+'Extra'),
                    live.split('  Client:')[0], live.replace('pid=11931','pid=0')]:
        service.write_text(invalid)
        run('provider_up',False)
    service.write_text(live)
    run('provider_up',True)
    run('start_provider',True)
    run('stop_provider',True)
    requests = d/'requests'
    assert requests.read_text()=='exempt\n'
    requests.unlink()
    service.write_text(stale)
    (d/'denied').touch()
    run('start_provider',False)
    assert requests.read_text()=='exempt\n'
    (d/'denied').unlink()
    (d/'error').touch()
    assert 'app is in background' in run('start_provider',False)
    (d/'error').unlink()
    requests.unlink()
    run('start_provider',True)
    run('renew_provider',False,'100','222')
    (d/'session').touch()
    (d/'module.prop').write_text('version=0.2.1\n')
    status = run('snapshot',True).splitlines()
    assert {'state=on','provider=1','sender=idle'} <= set(status), status
    (d/'had_link').touch()
    status = run('snapshot',True).splitlines()
    assert {'state=recovery','wifi=enabled','server=1','provider=1'} <= set(status), status
    (d/'had_link').unlink()
    run('renew_provider',False,'100','333')
    run('renew_provider',True,'100','222')
    service.write_text(stale)
    status = run('snapshot',True).splitlines()
    assert {'state=recovery','provider=0','sender=unknown'} <= set(status), status
    run('renew_provider',False,'100','222')
    run('stop_provider',True)
    assert not (d/'renew').exists()
    assert requests.read_text().splitlines()==['exempt',f'startservice --user 0 -n {comp}','exempt',f'stopservice --user 0 -n {comp}']
    assert not (d/'provider').exists()
    print('PASS live owner service, stale records, PID reuse, startup errors, temporary exemption and ownership')
