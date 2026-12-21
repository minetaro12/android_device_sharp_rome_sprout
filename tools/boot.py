"""Extract an exact S2021 prebuilt or validate an unsigned recovery-as-boot image."""
import argparse
import gzip
import hashlib
from pathlib import Path
import struct
import sys
import zlib

STOCK = "c0683973948e58afdb9f9d5032311aad22313cde1df705d04f97a20c1bc0c0c3"
KERNEL = "0bc0bea5ef40eb8f222ca65b96b3c5560da7df9cfd81848557f707f3e444048d"
MODULE = "d1909b5d8aef8493c477d5c23ef4f464ab1460e5d229b268679620fdc7894115"
INIT = "system/etc/init/hw/init.rc"
PAGE = 2048
ROOT = Path(__file__).resolve().parents[1]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def align(n, block=PAGE):
    return (n + block - 1) // block * block


def files(blob):
    """Read newc names without extracting paths from an untrusted archive."""
    pos = 0
    entries = {}
    while True:
        require(blob[pos:pos+6] == b"070701", "invalid newc record")
        size = int(blob[pos+54:pos+62], 16)
        length = int(blob[pos+94:pos+102], 16)
        pos += 110
        require(0 < length <= len(blob)-pos and blob[pos+length-1] == 0, "bad name")
        name = blob[pos:pos+length-1].decode()
        if name == "TRAILER!!!":
            return entries
        pos = align(pos+length, 4)
        require(pos+size <= len(blob), "truncated ramdisk")
        entries[name] = blob[pos:pos+size]
        pos = align(pos+size, 4)


def check_kernel(kernel, recovery):
    if not recovery:
        require(digest(kernel) == KERNEL, "kernel or appended DTBs changed")
        return
    dec = zlib.decompressobj(31)
    raw = dec.decompress(kernel)
    require(dec.eof and digest(raw) == "bd170e833424288558c64969076a6cd42d9289a3386dbf6e165b042d5663e437",
            "expected S2021 recovery kernel")
    require(digest(dec.unused_data) == "c8a9a008b29ff33b5b361aa36a94a2ab212ab242e197b39e56748eb4477d03c6",
            "changed DTBs")


def legacy_header(data, recovery=False):
    """Validate unsigned v0 output, then match the two S2021 header conventions."""
    require(data[:8] == b"ANDROID!", "bad boot magic")
    k, _, r, _, second, sa, _, page, version = struct.unpack_from("<9I", data, 8)
    require((second, page, version) == (0, PAGE, 0) and sa in (0, 0x80f00000),
            "unexpected second stage or header")
    start = PAGE + align(k)
    require(start + align(r) == len(data), "unexpected payload length or trailer")
    kernel = data[PAGE:PAGE+k]
    check_kernel(kernel, recovery)
    # Lineage includes an extra zero size for the absent standalone DT.
    h = hashlib.sha1()
    for section in (kernel, data[start:start+r], b""):
        h.update(section)
        h.update(struct.pack("<I", len(section)))
    stock_id = h.digest()
    h.update(bytes(4))
    require(data[576:596] in (stock_id, h.digest()), "unexpected boot image ID")
    header = bytearray(data[:PAGE])
    struct.pack_into("<I", header, 28, 0x80f00000)
    header[576:596] = stock_id
    return header


def adapt(path):
    require(path.stat().st_size <= 67108864, "boot exceeds 64 MiB")
    data = path.read_bytes()
    header = legacy_header(data)
    print(f"second_addr={struct.unpack_from('<I', data, 28)[0]:#x} -> 0x80f00000; "
          f"ID={data[576:596].hex()} -> {header[576:596].hex()}")
    with path.open("r+b") as output:
        output.write(header)


def check_init(entries, stock):
    # Android 10 stock recovery used /init.rc. Android 11 installs it under hw/.
    name = "init.rc" if stock else "system/etc/init/hw/init.rc"
    require(entries.get(name), f"missing {name}")
    require(b"import /init.recovery.${ro.hardware}.rc" in entries[name],
            f"missing hardware recovery import in {name}")


def inspect(path, extract):
    require(path.stat().st_size <= 67108864, "boot exceeds 64 MiB")
    data = path.read_bytes()
    require(data[:8] == b"ANDROID!", "bad boot magic")
    k, ka, r, ra, second, sa, tags, page, version = struct.unpack_from("<9I", data, 8)
    require((ka, ra, second, sa, tags, page, version) ==
            (0x80008000, 0x81000000, 0, 0x80f00000, 0x80000100, PAGE, 0),
            "unexpected S2021 boot layout")
    kernel = data[PAGE:PAGE+k]
    if extract:
        check_kernel(kernel, False)
    start = PAGE + align(k)
    end = start + align(r)
    require(end <= len(data), "truncated boot image")
    cmd = b"".join(data[a:b].split(b"\0")[0] for a, b in [(64, 576), (608, 1632)])
    for arg in (b"androidboot.hardware=qcom", b"androidboot.usbconfigfs=false",
                b"androidboot.bootdevice=7824900.sdhci"):
        require(arg in cmd.split(), f"missing {arg!r}")
    ramdisk = data[start:start+r]
    entries = files(gzip.decompress(ramdisk))
    for name in ("init", "init.recovery.qcom.rc", "system/bin/recovery",
                 "system/bin/adbd", "system/etc/recovery.fstab"):
        require(entries.get(name), f"missing {name}")
    if extract:
        check_init(entries, True)
        require(digest(data) == STOCK, "expected unmodified S2021 boot_b.img")
        out = ROOT / "prebuilt"
        out.mkdir(exist_ok=True)
        # Public verification key shared by the stock SAR root and boot ramdisk.
        require(digest(entries["verity_key"]) ==
                "b71362eb96fa27427025644c973ab79cb86796ff3b8578589eedbd71fa02bfd2",
                "unexpected S2021 verity public key")
        for name, blob in [("verity_key", entries["verity_key"]), ("kernel.gz-dtb", kernel), ("stock-ramdisk.cpio.gz", ramdisk),
                           ("stock-header.bin", data[:PAGE])]:
            (out / name).write_bytes(blob)
    else:
        require(b"skip_initramfs" not in cmd.split(), "ramdisk skipped")
        require(end == len(data), "unexpected trailer on unsigned recovery")
        check_init(entries, False)
        require(legacy_header(data, recovery=True) == data[:PAGE], "wrong S2021 image ID")
        require(digest(entries.get("lib/modules/synaptics_ts.ko", b"")) == MODULE, "wrong touch module")
        for name in ("modules.load", "modules.load.recovery", "modules.dep"):
            expected = b"synaptics_ts.ko:" if name == "modules.dep" else b"synaptics_ts.ko"
            require(entries.get("lib/modules/" + name, b"").strip() == expected, f"wrong {name}")
        require(b"ro.adb.nonblocking_ffs=false" in entries["prop.default"].splitlines(), "wrong FFS mode")
        require(entries[INIT].endswith((ROOT / "recovery/usb.rc").read_bytes()), "missing USB setup")
        require(b"mount functionfs fastboot " not in entries[INIT], "duplicate FFS mount")
        for name, src in [("init.recovery.qcom.rc", "recovery/root/init.recovery.qcom.rc"),
                          ("system/etc/recovery.fstab", "recovery.fstab")]:
            require(entries[name] == (ROOT / src).read_bytes(), f"wrong {name}")
    print(f"boot={digest(data)} kernel={digest(kernel)} ramdisk={digest(ramdisk)}")
    print(f"entries={len(entries)} payload={end} trailing={len(data)-end}")
    print(cmd.decode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["extract", "check", "adapt-unsigned"])
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "adapt-unsigned":
            adapt(args.image)
        else:
            inspect(args.image, args.action == "extract")
    except (ValueError, OSError, EOFError, struct.error, zlib.error) as exc:
        sys.exit(str(exc))
