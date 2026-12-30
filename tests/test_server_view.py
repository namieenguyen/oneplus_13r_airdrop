"""Reproduce the 13R NoMount file identity mismatch in an isolated Linux mount namespace."""
import os, subprocess, tempfile
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
bb=Path('out/busybox').resolve()
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)
    for path in ['module/server','module/system/system_ext/bin','global/bin','state']:
        (root/path).mkdir(parents=True)
    src=root/'module/server/mosey_server'
    src.write_text('test executable')
    src.chmod(0o755)
    (root/'module/system/system_ext/bin/mosey_server').hardlink_to(src)
    public=root/'global/bin/mosey_server'
    public.write_bytes(src.read_bytes())
    (root/'state/app_v2.xml').write_text('enabled')
    # SELinux labels captured from the phone. Linux bind, inode and namespace checks are real.
    script=Path('variants/ksu/mosey.sh').read_text().replace('/system/bin/ls -Zd','show_label')
    body=script+"""
M=$1/module
R=$1/state
BB=$2
mode=$3
SERVER=$1/global/bin/mosey_server
FILTER=$R/app_v2.xml
LIB=/dev/null
VINTF=/dev/null
EDIT=good
digest() { echo good; }
cmp() { :; }
say() { echo "$*"; }
package_ready() { :; }
refresh_manifest() { :; }
registered() { return 1; }
pidof() { return 1; }
show_label() {
    label=replace_splash_logo_exec
    if [ "$1" -ef "$M/server/mosey_server" ] && [ "$mode" != damaged ]; then label=mosey_server_exec; fi
    echo "u:object_r:${label}:s0 $1"
}
check_userspace || exit 1
[ "$mode" != altered ] || mode=damaged
setup_server_view || exit 2
[ "$SERVER" -ef "$M/server/mosey_server" ] || exit 3
echo "PASS private view of the exact correctly labeled server"
"""
    for mode,expected in [('good',0),('damaged',1),('altered',2)]:
        p=subprocess.run([bb,'unshare','-Ur','-m','--propagation','private',bb,'ash','-c',body,'view',root,bb,mode],capture_output=True,text=True)
        assert p.returncode==expected,(p.returncode,p.stdout,p.stderr)
        if expected==1: assert 'wrong label' in p.stdout
        if expected==2: assert 'identity or label mismatch' in p.stdout
        assert not public.samefile(src)
    print('PASS real private bind with simulated NoMount labels, incorrect labels rejected before and after mounting')
    print('PASS original global view unchanged')
