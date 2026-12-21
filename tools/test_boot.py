"""Run with python3 -B tools/test_boot.py /path/to/boot_b.img."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import boot


class BootTest(unittest.TestCase):
    def test_stock(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(boot, "ROOT", Path(tmp)):
            boot.inspect(stock, True)
            prebuilt = Path(tmp) / "prebuilt"
            self.assertEqual(boot.digest((prebuilt / "kernel.gz-dtb").read_bytes()), boot.KERNEL)
            self.assertEqual((prebuilt / "stock-ramdisk.cpio.gz").stat().st_size, 10548931)
            with self.assertRaisesRegex(ValueError, "unexpected trailer"):
                boot.inspect(stock, False)

    def test_recovery_init(self):
        name = "system/etc/init/hw/init.rc"
        rc = b"import /init.recovery.${ro.hardware}.rc\n"
        boot.check_init({name: rc}, False)
        with self.assertRaisesRegex(ValueError, "missing system/etc/init/hw/init.rc"):
            boot.check_init({"init.rc": rc}, False)
        with self.assertRaisesRegex(ValueError, "missing hardware recovery import"):
            boot.check_init({name: b"on init"}, False)

    def test_lineage_header(self):
        data = bytearray(stock.read_bytes()[:43241472])
        header = data[:boot.PAGE]
        self.assertEqual(boot.legacy_header(data), header)
        data[28:32] = bytes(4)
        data[576:596] = bytes.fromhex("596fd4e3dc93344ee3fcef5b03196d9cfecb75d8")
        self.assertEqual(boot.legacy_header(data), header)
        data[576] ^= 1
        with self.assertRaisesRegex(ValueError, "image ID"):
            boot.legacy_header(data)
        with self.assertRaisesRegex(ValueError, "trailer"):
            boot.legacy_header(data + b"trailer")

    def test_corrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.img"
            data = bytearray(stock.read_bytes())
            for offset, error in [(0, "magic"), (36, "layout"), (2048, "DTBs"), (-1, "unmodified")]:
                data[offset] ^= 1
                path.write_bytes(data)
                with self.assertRaisesRegex(ValueError, error):
                    boot.inspect(path, True)
                data[offset] ^= 1
            path.write_bytes(data[:33000000])
            with self.assertRaisesRegex(ValueError, "truncated"):
                boot.inspect(path, False)
            with path.open("ab") as file:
                file.truncate(67108865)
            with self.assertRaisesRegex(ValueError, "64 MiB"):
                boot.inspect(path, False)


if __name__ == "__main__":
    stock = Path(sys.argv.pop(1))
    unittest.main()
