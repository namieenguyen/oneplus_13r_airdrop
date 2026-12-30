"""Assemble the separate EZJB runtime variant, retaining the original boot scripts."""
from pathlib import Path
import re
import subprocess
from package_ezjb import collect, pins, fw, dist


def build_id(path):
    notes = subprocess.check_output(['llvm-readelf', '-n', path], text=True)
    return re.search(r'Build ID: ([a-f0-9]{40})\b', notes)[1]


def add_runtime(files, include):
    def edit(name, before, after):
        if files[name].count(before.encode()) != 1:
            raise ValueError(f'Unexpected template in {name}: {before}')
        files[name] = files[name].replace(before.encode(), after.encode())

    subprocess.run(['bash', 'scripts/build_kiwi_cache.sh'], check=True)
    subprocess.run(['python3', 'scripts/verify.py', '--ezjb'], check=True)
    collect()  # Check both build outputs against the saved EZJB verification report.
    helper = Path('dist/runtime/kiwi_cache.ko')
    include('kernel/kiwi_cache.ko', helper)
    for name, digest in pins.items():
        include('firmware/' + name, fw/name, digest)
    for name, old in [('qca_cld3_kiwi_v2.ko', 'c400666e8b9809acb8ad8a6c5817dbd4e4ffe4c1'),
                      ('wonder.ko', 'e5d1712351e97cf1d28ed9d8a5df321a1bf0a66a')]:
        path = dist/name
        include('kernel/' + name, path)
        edit('target.sh', old, build_id(path))
    include('sources/kiwi-ezjb.patch', 'patches/kiwi-ezjb.patch')
    include('sources/kernel-verification.txt', dist/'verification.txt')
    include('sources/build_kiwi_cache.sh', 'scripts/build_kiwi_cache.sh')
    for path in sorted(Path('kernel/cache').iterdir()):
        include('sources/cache/' + path.name, path)
    variant = Path('variants/runtime')
    for name in ('module.prop', 'README.md'):
        files[name] = (variant/name).read_bytes()
    include('firmware.sh', variant/'firmware.sh')
    include('cleanup.sh', variant/'cleanup.sh')
    files['sepolicy.rule'] += b'\n' + (variant/'tun.rule').read_bytes()
    include('validate.sh', variant/'validate.sh')
    common, sep, _ = files['radio.sh'].partition(b'start_radio() {')
    if not sep:
        raise ValueError('Missing radio controls')
    files['radio.sh'] = (common + f'CACHE_ID={build_id(helper)}\n'.encode() +
                         b'. "$M/firmware.sh"\n' + (variant/'session.sh').read_bytes())
    edit('customize.sh', '            *) abort "Cannot verify running module.',
         '            698bc722b96fddc9c1389d7c491e73866974b4a9545aa0e637bd90913da0df71) old_version=0.2.4 ;;\n'
         '            97f4b4e0c18d44f41d5cd73eeee3a8bd1de688d6113681b164ee203658ef069b) old_version=0.3.0 ;;\n'
         '            *) abort "Cannot verify running module.')
    edit('customize.sh', 'No automatic driver swap. No firmware changes.',
         'Stock Wi-Fi at boot. Enabling AirDrop swaps both driver and firmware.')
    edit('control.sh', 'cleanup() {', '. "$M/cleanup.sh" || exit 1\ncleanup() {')
    edit('control.sh', '    stop_provider\n    if radio_safe && stop_server && restore_radio; then',
         '    stop_sharing || return 1\n    if radio_safe && restore_radio; then')
    edit('control.sh', '''        if [ -e /sys/class/net/wondertap0 ] || [ -e /sys/class/net/wonder0 ]; then
            say "Finish your transfer and close Quick Share before stopping."
            return 1
        fi
''', '')
    edit('control.sh', '    if [ -e "$R/session" ]; then',
         '    [ ! -e "$R/transition" ] || { require_reboot; return 1; }\n    if [ -e "$R/session" ]; then')
    edit('control.sh', 'start_provider && bound && wifi_is enabled',
         'start_provider && touch "$R/provider_ready" && bound && wifi_is enabled')
    # Android's active country-code listener throws in the stock app without
    # coarse location. Keep it outside the automatic grant list.
    edit('mosey.sh', '    NEED=\n', '''    NEED=
    COARSE=$(printf '%s\\n' "$data" | awk '
        /^    User [0-9]+:/ {owner=($2=="0:")}
        owner && $1=="android.permission.ACCESS_COARSE_LOCATION:" && $2 ~ /^granted=true/ {print "yes"; exit}')
''')
    edit('control.sh', '    check_userspace\n', '''    check_userspace || return 1
    [ "$COARSE" = yes ] || {
        say "Mosey needs approximate location for the Wi-Fi country code. Check Android app permissions."
        return 1
    }
''')
    edit('status.sh', '    elif [ "$permits" != 0 ]; then state=permissions',
         '    elif [ "$COARSE" != yes ]; then state=location\n    elif [ "$permits" != 0 ]; then state=permissions')
    edit('webroot/app.js', "      case 'permissions':", """      case 'location':
        value('permissions', 'Needed', 'attention');
        card(state, 'Location required', 'AirDrop is off', 'Check permissions',
          'Allow approximate location for Mosey in Android app settings, then refresh. Wi-Fi uses it to check the country code.');
        break;
      case 'permissions':""")
    edit('webroot/app.js', 'KIWI · 5.2.1.110C', 'KIWI · 5.2.1.139P')
    edit('control.sh', 'Press Action again within 60 seconds ONLY to try the driver.',
         'Press Action again within 60 seconds ONLY to swap driver and firmware.')
    edit('control.sh', 'Radio startup failed. Attempting rollback.',
         'Radio startup failed. Checking whether rollback is safe.')
    edit('webroot/app.js', 'Switching drivers briefly disconnects Wi-Fi and may reboot your phone.',
         'Experimental driver and firmware swap. Wi-Fi will disconnect and the phone may crash.')
    edit('webroot/app.js', 'Turning off restores stock Wi-Fi.',
         'Turning off restores the stock driver and firmware.')
    edit('status.sh', '    if ! radio_safe; then',
         '    if { [ "$busy" = 0 ] && [ -e "$R/transition" ]; } || ! radio_safe; then')
