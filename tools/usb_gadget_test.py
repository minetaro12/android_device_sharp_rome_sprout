"""Temporary S3-SH Recovery: legacy USB setup and read-only diagnostics."""
import argparse
from pathlib import Path

from boot import require
from usb_ffs_test import run

BASE = "6b4b02377460ec59c7e16b485ab0b382595670c927f2cc7d6225f7ffd05b4b1d"
INIT = "system/etc/init/hw/init.rc"
USB = "/sys/class/android_usb/android0"


def diagnostics():
    # Static commands only. Avoid init variable expansion in the shell command.
    commands = ["echo ===S3SH-USB-BEGIN==="]
    for prop in ("sys.usb.config", "sys.usb.state", "sys.usb.ffs.ready", "init.svc.adbd"):
        commands.append(f"echo -n {prop}=; getprop {prop}")
    for node in ("enable", "state", "functions", "idVendor", "idProduct", "f_ffs/aliases"):
        commands.append(f"echo -n {node}=; cat {USB}/{node}; echo")
    commands += [
        "ls /dev/usb-ffs/adb",
        "dmesg | grep -iE 'android_usb|android0|usb-ffs|functionfs|msm_hsusb|avc:.*denied.*usb' | tail -20",
        "echo ===S3SH-USB-END===",
    ]
    command = "sleep 4; { " + "; ".join(commands) + "; } >>/tmp/recovery.log 2>&1"
    return f"""
service s3sh_usb_diag /system/bin/sh -c "{command}"
    disabled
    oneshot
    user root
    seclabel u:r:recovery:s0

on property:sys.usb.state=adb
    start s3sh_usb_diag

on property:sys.usb.state=sideload
    start s3sh_usb_diag
"""


def changes(entries):
    require(b"ro.adb.nonblocking_ffs=false\n" in entries["prop.default"], "missing legacy FFS")
    rc = entries[INIT].decode()
    old = "on property:sys.usb.config=adb\n    start adbd\n"
    require(rc.count(old) == 1, "unexpected adbd trigger")
    rc = rc.replace(old, old.replace("=adb", "=adb && property:sys.usb.configfs=1"))
    for mode in ("adb", "sideload"):
        trigger = f"on property:sys.usb.config={mode} && property:sys.usb.configfs=0\n"
        require(rc.count(trigger) == 1, "unexpected USB trigger")
        start = rc.index(trigger) + len(trigger)
        end = rc.index("\n\n", start)
        require("idProduct D001" in rc[start:end], "unexpected USB product")
        lines = [f"write {USB}/{key} {value}" for key, value in (
            ("enable", "0"), ("idVendor", "18d1"), ("idProduct", "4EE7"),
            ("functions", "adb"), ("enable", "1"))]
        if mode == "adb":
            lines.append("start adbd")
        lines.append("setprop sys.usb.state ${sys.usb.config}")
        rc = rc[:start] + "\n".join("    " + line for line in lines) + rc[end:]
    return {INIT: (rc + diagnostics()).encode()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    run(args.source, args.output, args.verify, baseline=BASE, changes=changes)
