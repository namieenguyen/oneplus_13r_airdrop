"""Replay observed v0.1.1 denials against explicit rules and exercise real ash checks with fixtures."""
from pathlib import Path
import os, subprocess, tempfile

os.chdir(Path(__file__).resolve().parents[1])
rules=Path('variants/ksu/sepolicy.rule').read_text().splitlines()
streams=[r for r in rules if r.startswith('allow mosey_server ') and 'unix_stream_socket' in r]
assert streams==['allow mosey_server mosey_server unix_stream_socket { create read write getattr getopt setopt shutdown }'], streams
print('PASS Mosey self socket pair rule matches the live SIGTRAP fix')
# These checks concern explicit allow rules in this module only, not the full Android policy.
def self_perms(cls):
    prefix=f'allow mosey_server mosey_server {cls} '
    return {word for line in rules if line.startswith(prefix)
            for word in line[len(prefix):].strip('{} ').split()}
audit=[('process','getsched'),('dir','search')]
missing=[(cls,perm) for cls,perm in audit if perm not in self_perms(cls)]
assert not missing, f'Unhandled observed startup denials: {missing}'
assert {'getattr','read'} <= self_perms('lnk_file')
assert {'open','read','getattr'} <= self_perms('file')
assert 'enforce mosey_server' in rules
assert not any('*' in rule or rule.startswith('permissive') for rule in rules if rule.startswith(('allow','permissive')))
print('PASS explicit same-domain SELinux rules cover both observed AVCs and read-only process inspection')
# On CPH2645 both servicemanager.ready and servicemanager.installed map to this type.
prop_rules=[line for line in rules if line.startswith('allow mosey_server servicemanager_prop ')]
assert prop_rules==['allow mosey_server servicemanager_prop file { getattr open read map }'], prop_rules
assert 'allow mosey_server binder_device lnk_file { getattr read }' in rules
assert 'allow mosey_server binderfs dir search' in rules
print('PASS read-only service manager property rule and Binder device path traversal')
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    server=root/'server/mosey_server'
    server.parent.mkdir()
    server.touch()
    proc=root/'proc/25506'
    (proc/'attr').mkdir(parents=True)
    (proc/'exe').symlink_to(server)
    (root/'pid').write_text('25506 1111\n')
    (proc/'stat').write_text('25506 (mosey_server) S '+'0 '*18+'1111\n')
    (proc/'attr/current').write_bytes(b'u:r:mosey_server:s0\x00')
    status="Uid: 1000 1000 1000 1000\nGid: 1000 1000 1000 1000\nGroups: 3003\n"
    status+=''.join(f'Cap{k}: 0000000000003000\n' for k in ['Inh','Prm','Eff','Bnd','Amb'])
    (proc/'status').write_text(status)
    body=Path('variants/ksu/mosey.sh').read_text().replace('/proc/',tmp+'/proc/')+"""
M=$1
R=$1
state=$2
registered() { [ "$state" = "ok" ]; }
say() { echo "$*"; }
if healthy; then echo ready; else say "$START_ERROR"; fi
"""
    def test(expected,mode='fail'):
        actual=subprocess.check_output(['out/busybox','ash','-c',body,'startup',tmp,mode],text=True).strip()
        assert expected in actual, (expected,actual)
    test('ready','ok')
    test('Binder')
    (proc/'status').write_text(status.replace('3000','3001'))
    test('capabilities','ok')
    (proc/'status').write_text(status.replace('1000','0'))
    test('UID','ok')
    (proc/'attr/current').write_text('u:r:ksu:s0')
    test('SELinux','ok')
    (proc/'exe').unlink()
    test('executable','ok')
    (proc/'stat').unlink()
    test('exited','ok')
print('PASS separate diagnostics for exited process, executable, SELinux, UID, capabilities and Binder')

# Model a linker failure with a real short-lived child, without Android or mount operations.
with tempfile.TemporaryDirectory() as tmp:
    source=Path('variants/ksu/mosey.sh').read_text().replace('/system/bin/chcon','mock_chcon')
    body=source+"""
R=$1
M=$1
BB=unused
mock_chcon() { :; }
setsid() { sleep 0.2; echo "synthetic linker failure" >&2; exit 127; }
wait_for() { sleep 0.5; healthy; }
say() { echo "$*"; }
launch_server
"""
    result=subprocess.run(['out/busybox','ash','-c',body,'launch',tmp],text=True,capture_output=True)
    assert result.returncode==1 and 'status 127' in result.stdout, result
    assert 'synthetic linker failure' in (Path(tmp)/'launch.log').read_text()
print('PASS early child exit status 127 and separate stderr capture')
