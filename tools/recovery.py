"""S2021 recovery inputs and legacy USB adaptation for the exported boot.img."""
import argparse
import gzip
from pathlib import Path
import struct
import subprocess
import zlib

from boot import MODULE, INIT, ROOT, PAGE, KERNEL, align, digest, files, require, legacy_header, inspect
from usb_ffs_test import replace_entry, patch_ffs
from ramdisk_test import OLD, NEW, image_id

COMMON = "d391d23e0b0e104ea9f609e5a36cab7847de174252f22dd47bab7d914291bd88"


def prepare(odm):
    out = ROOT / "prebuilt"
    kernel = (out / "kernel.gz-dtb").read_bytes()
    require(digest(kernel) == KERNEL, "not S2021")
    dec = zlib.decompressobj(31)
    raw = dec.decompress(kernel)
    require(dec.eof and raw.count(OLD) == 1 and NEW not in raw, "unexpected kernel")
    module = subprocess.check_output(["debugfs", "-R", "cat /lib/modules/synaptics_ts.ko", str(odm)])
    require(digest(module) == MODULE, "expected S2021 odm_b.img")
    patched = gzip.compress(raw.replace(OLD, NEW), compresslevel=9, mtime=0) + dec.unused_data
    (out / "recovery-kernel.gz-dtb").write_bytes(patched)
    (out / "synaptics_ts.ko").write_bytes(module)


def usb_init(original):
    require(digest(original) == COMMON, "common recovery init changed; review legacy USB triggers")
    rc = original.decode().replace("f_ffs/aliases adb,fastboot", "f_ffs/aliases adb")
    rc = rc.replace("iSerial ${ro.serialno}", "iSerial ${ro.serialno:-S3SHRECOVERY}")
    rc = "".join(line for line in rc.splitlines(True)
                 if not line.strip().startswith("mount functionfs fastboot "))
    rc = rc.replace("on property:sys.usb.config=adb\n",
                    "on property:sys.usb.config=adb && property:sys.usb.configfs=1\n")
    none = "on property:sys.usb.config=none && property:sys.usb.configfs=0\n"
    rc = rc.replace(none, none + "    setprop sys.usb.ffs.ready 0\n")
    for mode in ("adb", "sideload"):
        start = rc.index(f"on property:sys.usb.config={mode} && property:sys.usb.configfs=0\n")
        rc = rc[:start] + rc[rc.index("\n\n", start)+2:]
    return rc.encode() + b"\n" + (ROOT / "recovery/usb.rc").read_bytes()


def export(src, dest):
    require(src.stat().st_size <= 67108864, "oversized input")
    data = src.read_bytes()
    header = legacy_header(data, recovery=True)
    k, _, r = struct.unpack_from("<3I", data, 8)
    start = PAGE + align(k)
    archive = gzip.decompress(data[start:start+r])
    entries = files(archive)
    updates = patch_ffs(entries)
    updates[INIT] = usb_init(entries[INIT])
    for name, content in updates.items():
        archive = replace_entry(archive, name, content)
    rd = gzip.compress(archive, compresslevel=9, mtime=0)
    struct.pack_into("<I", header, 16, len(rd))
    header[576:596] = image_id(data[PAGE:PAGE+k], rd)
    result = header + data[PAGE:start] + rd.ljust(align(len(rd)), b"\0")
    require(len(result) <= 67108864, "oversized output")
    with dest.open("xb") as f:
        f.write(result)
    try:
        inspect(dest, False)
    except Exception:
        dest.unlink()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("prepare").add_argument("odm", type=Path)
    build = sub.add_parser("export")
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.odm)
    else:
        export(args.source, args.output)
