"""Repack the tested first-stage Recovery with the 122541 kernel and its touch module."""
import gzip
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import zlib

from boot import align, digest, files, require
from ramdisk_test import PAGE, OLD, NEW, image_id, parse
from usb_ffs_test import replace_entry

root = Path(__file__).resolve().parents[2]
out = root/'roms/s3-sh/chatgpt/generated'
build = out/'builds/20261221-122541'
target = 'lib/modules/synaptics_ts.ko'
dest = out/'recovery-kernel-122541.img'


def main():
    base = (out/'recovery-touch-first-stage.img').read_bytes()
    require(digest(base)=='1d7767b1d3d004e356ebc3e26188d7ffea5a6b88f6f3aed57e330ab80ab5444c','baseline')
    _, dtbs, oldrd = parse(base)
    src = (build/'Image.gz-dtb').read_bytes()
    require(digest(src)=='de50dea71f0b301fdb32d22c3539ae1070e2fd33c31e440977c59b8b73e8504e','kernel')
    archive = build/'modules.tar.gz'
    require(digest(archive.read_bytes())=='55398c49e09cb37c197765931f4b6365ae24aca808843c5d5d4f2c72d0c89dd1','modules')
    subprocess.run([sys.executable,root/'android_local_manifests/scripts/verify-kernel-modules.py',build],check=True)
    dec = zlib.decompressobj(31)
    raw = dec.decompress(src)
    require(dec.eof and dec.unused_data==dtbs and raw.count(OLD)==1 and NEW not in raw,'kernel layout')
    with tarfile.open(archive) as tar:
        item, = [m for m in tar if m.isfile() and m.name.endswith('/synaptics_ts.ko')]
        module = tar.extractfile(item).read()
    require(b'depends=\0' in module,'extra module dependencies')
    original = gzip.decompress(oldrd)
    entries = files(original)
    packed = replace_entry(original,target,module)
    kernel = gzip.compress(raw.replace(OLD,NEW),compresslevel=9,mtime=0)+dtbs
    rd = gzip.compress(packed,compresslevel=9,mtime=0)
    header = bytearray(base[:PAGE])
    struct.pack_into('<I',header,8,len(kernel))
    struct.pack_into('<I',header,16,len(rd))
    header[576:596] = image_id(kernel,rd)
    image = bytes(header)+kernel.ljust(align(len(kernel)),b'\0')+rd.ljust(align(len(rd)),b'\0')
    k, trees, ramdisk = parse(image)
    require(k.count(NEW)==1 and k.replace(NEW,OLD)==raw and trees==dtbs,'unexpected kernel or DTB change')
    unpacked = gzip.decompress(ramdisk)
    require(files(unpacked)=={**entries,target:module},'unexpected ramdisk changes')
    require(replace_entry(unpacked,target,entries[target])==original,'cpio metadata')
    if dest.exists():
        require(dest.read_bytes()==image,'different image already exists')
    else:
        with dest.open('xb') as f:
            f.write(image)
    require(dest.read_bytes()==image,'readback')
    dest.with_suffix('.img.sha256').write_text(f'{digest(image)}  {dest.name}\n')
    print('module',len(module),digest(module))
    print('image',len(image),digest(image),dest.name)


if __name__=='__main__':
    main()
