"""Extract the reviewed v0.3.0 radio diagnostic for temporary use. No ADB calls."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import tarfile
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
archive = root/'dist/runtime/QuickShare-AirDrop-13R-CPH2645-500-v0.3.0.zip'
output = root/'out/kiwi-wifi-trial.tar'
expected = '2b55804f6d5524547cc3284f82948f7bb0fdab3c3817b2c040e718d0ee6264f4'
members = ('target.sh', 'radio.sh', 'firmware.sh', 'validate.sh',
           'kernel/kiwi_cache.ko', 'kernel/qca_cld3_kiwi_v2.ko',
           'firmware/amss20.bin', 'firmware/phy_ucode20.elf')


def trial_files(wonder_idle=False):
    data = archive.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError('Review the new archive before preparing a hardware trial')
    with ZipFile(BytesIO(data)) as z:
        files = {name: z.read(name) for name in members}
        if wonder_idle:
            files['kernel/wonder.ko'] = z.read('kernel/wonder.ko')
    # Read the temporary payload from the working directory. Keep the installed
    # module's state directory, lock, disable marker and fault interlocks.
    validate = files['validate.sh'].decode()
    original = '. /data/adb/modules/kiwi_mosey_13r/target.sh'
    if validate.count(original) != 1:
        raise ValueError('Unexpected validation entry point')
    validate = validate.replace(original, '''. ./target.sh || exit 1
[ ! -e "$M/disable" ] && [ ! -e "$M/remove" ] || exit 1
[ ! -e "$R/reboot" ] && [ ! -e "$R/donor" ] && [ ! -e "$R/firmware" ] || exit 1
M=$(pwd -P) || exit 1
case "$M" in /dev/kiwi-trial.??????) ;; *) exit 1 ;; esac''')
    if wonder_idle:
        validate, marker, _ = validate.partition('start_radio wifi-only || exit 1')
        if not marker:
            raise ValueError('Unexpected diagnostic entry point')
        validate = validate.replace('check-stock|wifi-round-trip)', 'wonder-idle)')
        validate += Path(__file__).with_name('wonder_idle.sh').read_text()
    else:
        # Remove the Wonder startup path even if this script is sourced manually.
        head, marker, tail = files['radio.sh'].partition(b'    [ "${1:-}" != wifi-only ] || return 0')
        if not marker or tail.count(b'\nrestore_radio() {') != 1:
            raise ValueError('Unexpected radio control flow')
        files['radio.sh'] = head + b'    return 0\n}\nrestore_radio() {' + tail.split(b'\nrestore_radio() {')[1]
    files['validate.sh'] = validate.encode()
    for path, body in files.items():
        if path.endswith('.sh'):
            subprocess.run([root/'out/busybox', 'ash', '-n'], input=body, check=True)
            if (not wonder_idle and b'wonder.ko' in body) or b'start_provider' in body or b'launch_server' in body:
                raise ValueError(f'Sharing action in {path}')
    files['runtime.sha256'] = ''.join(
        f'{sha256(content).hexdigest()}  {path}\n' for path, content in sorted(files.items())
    ).encode()
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wonder-idle', action='store_true', help='include Wonder for a two-minute idle check')
    args = parser.parse_args()
    files = trial_files(args.wonder_idle)
    if args.wonder_idle:
        output = output.with_name('kiwi-wonder-idle.tar')
    output.parent.mkdir(exist_ok=True)
    with tarfile.open(output, 'w') as tar:
        for path, content in sorted(files.items()):
            info = tarfile.TarInfo(path)
            info.size = len(content)
            info.mode = 0o600
            tar.addfile(info, BytesIO(content))
    with tarfile.open(output) as tar:
        assert tar.getnames() == sorted(files)
        for path, content in files.items():
            assert tar.extractfile(path).read() == content
    print(sha256(output.read_bytes()).hexdigest(), output)
