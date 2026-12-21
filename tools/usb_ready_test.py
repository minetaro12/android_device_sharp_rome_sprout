"""Temporary legacy USB test for S3-SH Recovery, without userspace fastboot."""
import argparse
from pathlib import Path

from boot import require
from usb_ffs_test import run
from usb_gadget_test import INIT, USB, diagnostics

BASE = "ec206b7ad05e71fc1508f18516d532614aa5bdb0a31432c2a5c3913fffdab2e7"


def changes(entries):
    rc = entries[INIT].decode()
    old = diagnostics()
    require(rc.endswith(old), "unexpected diagnostic service")
    rc = rc[:-len(old)]
    rc = rc.replace("f_ffs/aliases adb,fastboot", "f_ffs/aliases adb")
    rc = rc.replace("iSerial ${ro.serialno}", "iSerial ${ro.serialno:-S3SHRECOVERY}")
    rc = "".join(line for line in rc.splitlines(True)
                 if not line.strip().startswith("mount functionfs fastboot "))
    none = "on property:sys.usb.config=none && property:sys.usb.configfs=0\n"
    rc = rc.replace(none, none + "    stop s3sh_usb_diag\n    setprop sys.usb.ffs.ready 0\n")
    # Keep the state handshake so recovery can start minadbd.
    # Use init for sysfs writes, preserving its permissions and error logging.
    service = old.split("on property:sys.usb.state=adb")[0]
    early = (f"{{ echo ===S3SH-USB-NOW===; getprop sys.usb.config; "
             f"echo -n enable=; cat {USB}/enable; echo -n state=; cat {USB}/state; "
             "ls /dev/usb-ffs/adb; } >>/tmp/recovery.log 2>&1; ")
    service = service.replace("sleep 4;", early + "sleep 4;")
    service = service.replace("android_usb|android0", "enable_store|gadget|android_usb|android0")
    service = service.replace("tail -20", "tail -32")
    for mode in ("adb", "sideload"):
        trigger = f"on property:sys.usb.config={mode} && property:sys.usb.configfs=0"
        start = rc.index(trigger + "\n")
        end = rc.index("\n\n", start)
        enable = f"    write {USB}/enable 1\n"
        require(enable in rc[start:end], "missing enable")
        rc = rc[:start] + rc[start:end].replace(enable, "") + rc[end:]
        service += (trigger + " && property:sys.usb.ffs.ready=1\n"
                    "    stop s3sh_usb_diag\n" + enable + "    start s3sh_usb_diag\n\n")
    return {INIT: (rc + service).encode()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    run(args.source, args.output, args.verify, baseline=BASE, changes=changes)
