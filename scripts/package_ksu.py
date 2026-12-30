"""Build a deterministic KernelSU archive from locally pinned inputs. No device access."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import argparse
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

os.chdir(Path(__file__).resolve().parents[1])
parser = argparse.ArgumentParser(description=__doc__)
variant_option = parser.add_mutually_exclusive_group()
variant_option.add_argument('--runtime', action='store_true', help='Build experimental on-demand EZJB package')
variant_option.add_argument('--release', action='store_true', help='Package the current module from build/modules')
parser.add_argument('--previous', type=Path, help='Carry forward upgrade fingerprints from the previous published ZIP')
args = parser.parse_args()
if args.previous and not args.release:
    parser.error('--previous requires --release')
refs = Path('source/references')
ultra, pro = refs/'ultra', refs/'pro'
for root, rev in [(ultra,'d38d17f8956844a07bc74c4642c6f7b2db620eca'),(pro,'ff7e1ad8fe869d7885d3e6c84afea016f2b0c383')]:
    if subprocess.check_output(['git','-C',root,'rev-parse','HEAD'],text=True).strip() != rev:
        raise SystemExit(f'Unrecognized checkout {root}')
files = {}
def include(name, path, digest=None):
    data = Path(path).read_bytes()
    if digest and sha256(data).hexdigest() != digest:
        raise SystemExit('Unexpected hash for '+str(path))
    if name in files:
        raise SystemExit('Duplicate '+name)
    files[name] = data

variant = Path('module' if args.release else 'variants/ksu')
for path in sorted(variant.iterdir()):
    if path.is_file() and (path.suffix=='.sh' or path.name in {'module.prop','sepolicy.rule','README.md'}):
        include(path.name,path)
for name in ('index.html','app.js','style.css'):
    include('webroot/'+name,variant/'webroot'/name)
if not (args.runtime or args.release):
    for name, digest in [
        ('qca_cld3_kiwi_v2.ko','0c32ee37057e31cee7da7574b755da22f94f97f34ce8924eaccc1dd7ac672f01'),
        ('wonder.ko','e6e5365f12de8187395626d5f8404d7b8bd3a0547ace85131447b70abd963f06')]:
        include('kernel/'+name, 'dist/'+name,digest)
for name, digest in [
    ('bin/mosey_server','68f798d3384800fabf81197b670de4defb61e222a458e7d579c1b418758105e5'),
    ('lib64/libmosey_daemon_ffi.so','7de30b96a0a413eb6348860e76fb2032edf7f350658857bea3c2862b666dd9e7'),
    ('etc/vintf/manifest/manifest_mosey.xml','0d0a28d2f7cf396ad7c700113853a78fd083b500e778fe3d016a61a9a10f577b')]:
    dest = 'server/mosey_server' if name=='bin/mosey_server' else 'system/system_ext/'+name
    include(dest,ultra/'on-device/payload/system_ext'/Path(name).name,digest)
for name, digest in [
    ('mosey_launch','2d5e2c226703732630353c6dcca6ac11196cf43fa0a1900aa407c48bcd9c5df0'),
    ('service_declaration_probe','1bf7903c341712340f511b90d084cd19b5cd074d6944e1d3de710cea04bce5c8')]:
    include('bin/'+name,pro/'module/bin'/name,digest)
    include('sources/'+name+'.c',pro/'module/src'/(name+'.c'))
include('sources/x300pro-LICENSE',pro/'LICENSE')
include('sources/AirDropVivoCN-LICENSE',ultra/'LICENSE')
if args.release:
    from package_release import add_release, write_update
    add_release(files, include, args.previous)
elif args.runtime:
    from runtime_ksu import add_runtime
    add_runtime(files, include)
else:
    include('sources/kiwi-wondertap.patch','patches/kiwi-wondertap.patch')
    include('sources/kiwi-wondertap-he.patch','patches/kiwi-wondertap-he.patch')
    include('sources/kiwi-rejoin.patch','patches/kiwi-rejoin.patch')
    include('sources/kiwi-wonder-recovery.patch','patches/kiwi-wonder-recovery.patch')
    include('sources/kernel-build.md','README.md')
    include('sources/kernel-verification.txt','dist/verification.txt')
def manifest(exclude=()):
    return ''.join(f'{sha256(data).hexdigest()}  {name}\n' for name,data in sorted(files.items())
                   if name not in exclude).encode()
# Installer inputs belong in payload.sha256 only. KernelSU may also update module.prop.
files['runtime.sha256']=manifest({'customize.sh','README.md','module.prop','upgrade.txt'})
files['payload.sha256']=manifest()
version=next(line.split('=',1)[1] for line in files['module.prop'].decode().splitlines() if line.startswith('version='))
out=Path('dist/runtime' if args.runtime else 'dist')/f'QuickShare-AirDrop-13R-CPH2645-500-v{version}.zip'
out.parent.mkdir(parents=True, exist_ok=True)
with ZipFile(out,'w') as z:
    for name,data in sorted(files.items()):
        entry=ZipInfo(name,(2026,12,29,0,0,0))
        entry.create_system=3
        exe=name.endswith('.sh') or '/bin/' in name or name.startswith(('bin/','server/'))
        entry.external_attr=(0o100755 if exe else 0o100644)<<16
        z.writestr(entry,data,compress_type=ZIP_DEFLATED,compresslevel=9)
checksum=f'{sha256(out.read_bytes()).hexdigest()}  {out.name}\n'
out.with_suffix('.zip.sha256').write_text(checksum)
if args.release:
    write_update(out, files['module.prop'])
print(checksum,end='')
