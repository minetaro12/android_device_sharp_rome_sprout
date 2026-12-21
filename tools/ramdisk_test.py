"""One temporary boot experiment based on the verified 20261221-044809 image."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import struct
import zlib

BASE = "b5c95b71bdc6ce37ab8fdbc7c78481c6faa37575be2ef6c270d4d36183e79393"
PAGE = 2048
OLD = b"\x00skip_initramfs\x00"
NEW = b"\x00want_initramfs\x00"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def align(size):
    return (size + PAGE - 1) // PAGE * PAGE


def parse(data):
    k, _, r = struct.unpack_from("<3I", data, 8)
    start = PAGE + align(k)
    require(len(data) == start + align(r) <= 67108864, "unexpected boot size")
    kernel = data[PAGE:PAGE+k]
    ramdisk = data[start:start+r]
    dec = zlib.decompressobj(31)
    raw = dec.decompress(kernel)
    require(dec.eof and dec.unused_data.startswith(b"\xd0\x0d\xfe\xed"), "missing DTBs")
    return raw, dec.unused_data, ramdisk


def image_id(kernel, ramdisk):
    h = hashlib.sha1()
    for blob in (kernel, ramdisk, b""):
        h.update(blob)
        h.update(struct.pack("<I", len(blob)))
    return h.digest()


def read_base(path):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == BASE, "unexpected baseline")
    raw, dtbs, ramdisk = parse(data)
    require(raw.count(OLD) == 1 and NEW not in raw, "unexpected kernel")
    print("Baseline verified. Kernel argument offset:", raw.index(OLD)+1)
    return data[:PAGE], raw, dtbs, ramdisk


def verify(data, base):
    header, original, dtbs, ramdisk = base
    raw, trees, rd = parse(data)
    require(raw.count(NEW) == 1 and raw.replace(NEW, OLD) == original, "unexpected kernel change")
    require(trees == dtbs and rd == ramdisk, "changed DTBs or ramdisk")
    k = struct.unpack_from("<I", data, 8)[0]
    expected = bytearray(header)
    struct.pack_into("<I", expected, 8, k)
    expected[576:596] = image_id(data[PAGE:PAGE+k], ramdisk)
    require(expected == data[:PAGE], "unexpected header change")
    print("Verified temporary boot only:", hashlib.sha256(data).hexdigest())


def create(dest, base):
    header, raw, dtbs, ramdisk = base
    kernel = gzip.compress(raw.replace(OLD, NEW), compresslevel=9, mtime=0) + dtbs
    image = bytearray(header)
    struct.pack_into("<I", image, 8, len(kernel))
    image[576:596] = image_id(kernel, ramdisk)
    image.extend(kernel.ljust(align(len(kernel)), b"\0"))
    image.extend(ramdisk.ljust(align(len(ramdisk)), b"\0"))
    verify(image, base)
    with dest.open("xb") as f:
        f.write(image)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--create", type=Path)
    group.add_argument("--create-local", type=Path, help="Repack only the pinned Recovery locally")
    group.add_argument("--verify", type=Path)
    args = parser.parse_args()
    base = read_base(args.base)
    if args.create:
        require(os.environ.get("SSH_CONNECTION") and os.path.ismount("/mnt/build"),
                "creation requires SSH on the mounted build host")
        create(args.create, base)
    elif args.create_local:
        create(args.create_local, base)
    elif args.verify:
        verify(args.verify.read_bytes(), base)
