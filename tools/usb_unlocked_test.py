"""Probe the S2021 legacy USB gadget flag before enabling normal recovery ADB."""
import argparse
from pathlib import Path

from boot import require
from usb_ffs_test import run
from usb_gadget_test import INIT, USB

BASE = "ea982ff09d1c637785a1b3b64d655d2497b6771b383e4adf2678c8c78e9ba31d"
LOG = "/tmp/s3sh-usb-before.log"


def probe():
    return (
        f"{{ echo ===S3SH-USB-PRE===; cd {USB} || exit 1; "
        "echo -n bootmode=; cat bootmode; echo; "
        "echo -n enable_before=; cat enable; echo; "
        "echo -n unlocked_before=; cat unlocked; echo; "
        "if grep -qx 0 unlocked; then "
        "echo 1 >unlocked && echo write=ok || echo write=failed; "
        "else echo write=skipped; fi; "
        "echo -n unlocked_after=; cat unlocked; echo; "
        f"}} >{LOG} 2>&1"
    )


def changes(entries):
    rc = entries[INIT].decode()
    trigger = ("on property:sys.usb.config=adb && property:sys.usb.configfs=0"
               " && property:sys.usb.ffs.ready=1\n    stop s3sh_usb_diag\n")
    require(rc.count(trigger + f"    write {USB}/enable 1\n") == 1, "unexpected ADB block")
    # Synchronous exec ensures the probe finishes before init writes enable.
    rc = rc.replace(trigger, trigger +
                    f'    exec u:r:recovery:s0 root root -- /system/bin/sh -c "{probe()}"\n')
    start = "{ echo ===S3SH-USB-NOW==="
    end = ">>/tmp/recovery.log 2>&1; sleep 4; { echo ===S3SH-USB-BEGIN==="
    require(rc.count(start) == rc.count(end) == 1, "unexpected diagnostics")
    # Buffer the immediate snapshot until recovery has printed its properties.
    rc = rc.replace(start, "{ if getprop sys.usb.config | grep -qx adb; then "
                    f"cat {LOG}; fi; echo ===S3SH-USB-NOW===")
    rc = rc.replace(end, ">/tmp/s3sh-usb-now.log 2>&1; sleep 4; "
                    "{ cat /tmp/s3sh-usb-now.log; echo ===S3SH-USB-BEGIN===; "
                    f"echo -n unlocked=; cat {USB}/unlocked; echo")
    rc = rc.replace("enable_store|gadget", "unlocked|cannot enable|enable_store|gadget")
    return {INIT: rc.encode()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    run(args.source, args.output, args.verify, baseline=BASE, changes=changes)
