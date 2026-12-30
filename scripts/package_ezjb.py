"""Build a private, deterministic early-init input archive. No installer or ADB."""
from hashlib import sha256
import gzip
import io
from pathlib import Path
import tarfile

root = Path(__file__).resolve().parents[1]
variant = root / 'variants/ezjb'
dist = root / 'dist/ezjb'
fw = root / 'inputs/firmware/s24-kiwi-c3-01013'
pins = {
    'amss20.bin': '069e3a59c42d3279c9eb0d8076a8e941c299e9a3d07b108d69ed80f461e83f54',
    'phy_ucode20.elf': 'a7ef3252b155babdde281e85ae03c06ca53ba8e4f431ba88c269d2b5482394eb',
}
prefix = 'vendor/etc/kiwi-ezjb/'
archive = dist / 'CPH2645-500-KIWI-139P-c3-01013.tar.gz'


def digest(data):
    return sha256(data).hexdigest()


def collect():
    files = {}
    for name, expected in pins.items():
        data = (fw/name).read_bytes()
        if digest(data) != expected:
            raise ValueError(f'Wrong firmware component {name}')
        files[prefix + name] = data
    report = (dist/'verification.txt').read_text()
    for name in ('qca_cld3_kiwi_v2.ko', 'wonder.ko'):
        data = (dist/name).read_bytes()
        if 'SHA-256: ' + digest(data) not in report:
            raise ValueError(f'Rerun verification for {name}')
        files[('optional/' if name == 'wonder.ko' else prefix) + name] = data
    driver = files[prefix+'qca_cld3_kiwi_v2.ko']
    if b'5.2.1.139P-260723A' not in driver or b'WLAN.HMT.2.0.c3-01013-' not in driver:
        raise ValueError('Expected the guarded 139P driver')
    script = (variant/'pre-cnss.sh').read_text()
    script = script.replace('@DRIVER@', digest(driver)).replace('@AMSS@', pins['amss20.bin'])
    files[prefix+'pre-cnss.sh'] = script.replace('@PHY@', pins['phy_ucode20.elf']).encode()
    files['README.md'] = (variant/'README.md').read_bytes()
    files['BOOT_SEQUENCE.md'] = (variant/'BOOT_SEQUENCE.md').read_bytes()
    files['verification.txt'] = report.encode()
    files['sources/kiwi-ezjb.patch'] = (root/'patches/kiwi-ezjb.patch').read_bytes()
    files['SHA256SUMS'] = ''.join(f'{digest(data)}  {name}\n' for name, data in sorted(files.items())).encode()
    return files


def package():
    files = collect()
    with gzip.GzipFile(archive, 'wb', compresslevel=6, mtime=0) as output, \
            tarfile.open(mode='w', fileobj=output) as tar:
        for name, data in sorted(files.items()):
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            entry.mode = 0o644
            tar.addfile(entry, io.BytesIO(data))
    with tarfile.open(archive) as tar:
        if tar.getnames() != sorted(files) or any(tar.extractfile(k).read() != v for k, v in files.items()):
            raise ValueError('Archive verification failed')
    line = f'{digest(archive.read_bytes())}  {archive.name}\n'
    archive.with_suffix('.gz.sha256').write_text(line)
    print(line, end='')


if __name__ == '__main__':
    package()
