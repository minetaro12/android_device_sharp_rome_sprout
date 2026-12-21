"""Single-property USB experiment on the S3-SH Recovery that reached the UI."""
import argparse
import gzip
from pathlib import Path
import struct

from boot import align, digest, files, require
from ramdisk_test import PAGE, image_id, parse

BASE = "21382920e568bb08b8a1318174f74acd0e051fe38275efdae288ad1b0c2db367"
PROP = b"ro.adb.nonblocking_ffs=false\n"


def replace_entry(cpio, target, content):
    # Modify the newc size and contents in the stream. Keep all other
    # entries verbatim, including ownership, file modes and symlink targets.
    pos = 0
    while True:
        require(cpio[pos:pos+6] == b"070701", "bad newc header")
        size = int(cpio[pos+54:pos+62], 16)
        namesize = int(cpio[pos+94:pos+102], 16)
        name = cpio[pos+110:pos+110+namesize-1]
        require(name != b"TRAILER!!!", f"missing {target}")
        start = align(pos + 110 + namesize, 4)
        end = align(start + size, 4)
        if name == target.encode():
            header_size = f"{len(content):08x}".encode()
            return (cpio[:pos+54] + header_size + cpio[pos+62:start] +
                    content.ljust(align(len(content), 4), b"\0") + cpio[end:])
        pos = end


def patch_ffs(entries):
    old = entries["prop.default"]
    require(old.endswith(b"\n") and b"nonblocking_ffs" not in old, "unexpected properties")
    return {"prop.default": old + PROP}


def run(src, dest, verify_only, *, baseline=BASE, changes=patch_ffs):
    base = src.read_bytes()
    require(digest(base) == baseline, "expected the known working S2021 Recovery")
    k = struct.unpack_from("<I", base, 8)[0]
    kernel = base[PAGE:PAGE+k]
    start = PAGE + align(k)
    original = gzip.decompress(parse(base)[2])
    before = files(original)
    updates = changes(before)
    expected = original
    for name, content in updates.items():
        expected = replace_entry(expected, name, content)
    if not verify_only:
        rd = gzip.compress(expected, compresslevel=9, mtime=0)
        image = bytearray(base[:start])
        struct.pack_into("<I", image, 16, len(rd))
        image[576:596] = image_id(kernel, rd)
        image.extend(rd.ljust(align(len(rd)), b"\0"))
        require(len(image) <= 67108864, "oversized boot image")
        with dest.open("xb") as output:
            output.write(image)
    result = dest.read_bytes()
    rd = parse(result)[2]
    header = bytearray(base[:PAGE])
    struct.pack_into("<I", header, 16, len(rd))
    header[576:596] = image_id(kernel, rd)
    require(result[:PAGE] == header and result[PAGE:start] == base[PAGE:start],
            "header, kernel or DTB changed unexpectedly")
    require(not any(result[start+len(rd):]), "nonzero padding")
    actual = gzip.decompress(rd)
    require(actual == expected, "unexpected archive change")
    after = files(actual)
    before.update(updates)
    require(before == after, "unexpected ramdisk entry change")
    print(f"Verified {len(after)} entries, {len(result)} bytes, SHA256 {digest(result)}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    run(args.source, args.output, args.verify)
