"""Exercise the export path with the original build and locally extracted inputs."""
import argparse
import gzip
from pathlib import Path
import struct
import tempfile

from boot import ROOT, PAGE, INIT, align, digest, files, require
from ramdisk_test import read_base, image_id
from recovery import export, replace_entry


def module_records(module):
    meta = ROOT / "recovery/modules"
    load = (meta / "modules.load").read_bytes()
    return {"lib": None, "lib/modules": None,
            "lib/modules/synaptics_ts.ko": module,
            "lib/modules/modules.dep": (meta / "modules.dep").read_bytes(),
            "lib/modules/modules.load": load,
            "lib/modules/modules.load.recovery": load}


def record(ino, path, data):
    name = path.encode() + b"\0"
    mode, links = (0o40755, 2) if data is None else (0o100644, 1)
    data = data or b""
    fields = (ino, mode, 0, 0, links, 0, len(data), 0, 0, 0, 0, len(name), 0)
    header = b"070701" + b"".join(b"%08x" % v for v in fields) + name
    return header.ljust(align(len(header), 4), b"\0") + data.ljust(align(len(data), 4), b"\0")


def test_export(source, tmp, output):
    header, _, _, original = read_base(source)
    kernel = (ROOT / "prebuilt/recovery-kernel.gz-dtb").read_bytes()
    module = (ROOT / "prebuilt/synaptics_ts.ko").read_bytes()
    archive = gzip.decompress(original)
    rc = (ROOT / "recovery/root/init.recovery.qcom.rc").read_bytes()
    archive = replace_entry(archive, "init.recovery.qcom.rc", rc)
    extra = module_records(module)
    require(not extra.keys() & files(archive).keys(), "existing module paths")
    archive = b"".join(record(i, path, data) for i, (path, data) in
                       enumerate(extra.items(), 0x70000001)) + archive
    rd = gzip.compress(archive, compresslevel=1, mtime=0)
    page = bytearray(header)
    struct.pack_into("<I", page, 8, len(kernel))
    struct.pack_into("<I", page, 16, len(rd))
    page[576:596] = image_id(kernel, rd)
    raw = tmp / "raw.img"
    raw.write_bytes(page + kernel.ljust(align(len(kernel)), b"\0") + rd.ljust(align(len(rd)), b"\0"))
    export(raw, output)
    result = output.read_bytes()
    off = PAGE + align(len(kernel))
    entries = files(gzip.decompress(result[off:off+struct.unpack_from("<I", result, 16)[0]]))
    before = files(gzip.decompress(original))
    require(entries.keys() - before.keys() == extra.keys(), "unexpected new files")
    require({k for k in before if before[k] != entries[k]} ==
            {INIT, "init.recovery.qcom.rc", "prop.default"}, "unexpected changes")
    require(entries[INIT].count(b"android0/unlocked 1") == 2, "missing USB setup")
    require(b"insmod " not in rc, "unexpected second-stage insmod")
    require(b"android0/idProduct D001" not in entries[INIT], "duplicate legacy trigger")
    print("Verified local export", digest(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        test_export(args.source, tmp, args.output or tmp / "boot.img")
