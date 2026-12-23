"""Read-only preflight for the S2021 system-only product. No build or device access."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def stock(part, path):
    data = subprocess.check_output(['debugfs', '-R', 'cat '+path, str(args.dump/(part+'_b.img'))],
                                   stderr=subprocess.DEVNULL)
    require(data, 'missing '+part+path)
    return data


def layout():
    # S2021 mounts these with DT, then vendor init handles the remaining fstab.
    dt = json.loads((args.report/'rome.json').read_text())
    prefix = '/firmware/android/fstab/'
    require(dt[prefix+'system/status'] == 'disabled', 'unexpected DT system mount')
    for part in ('vendor','odm','oem'):
        key = prefix+part+'/'
        require(dt[key+'status'] == 'ok' and dt[key+'fsmgr_flags'] == 'wait,verify,slotselect',
                'unexpected DT entry: '+part)
    manifest = ET.fromstring(stock('vendor','/etc/vintf/manifest.xml'))
    require(manifest.get('target-level') == '2', 'not FCM 2')
    require(stock('vendor','/etc/selinux/plat_sepolicy_vers.txt').strip() == b'29.0', 'policy version')
    props = stock('vendor','/default.prop').splitlines()
    require({b'ro.vndk.lite=true', b'ro.vndk.version=29', b'ro.adb.secure=1'} <= set(props),
            'unexpected vendor properties')
    raw = stock('vendor','/etc/fstab.qcom')
    require(hashlib.sha256(raw).hexdigest() ==
            'b0e2439f7f01774d5eeeb684e24d2e2ede90798ae302810c2179a3110d13ce01', 'unexpected fstab')
    rows = [line.split() for line in raw.decode().splitlines() if line.split() and not line.lstrip().startswith('#')]
    fstab = {r[1]: r for r in rows}
    require(len(rows) == len(fstab) and not {'/vendor','/odm','/oem'} & fstab.keys(), 'duplicate mounts')
    require(fstab['/'][4] == 'wait,slotselect,verify', 'root verity')
    require('forceencrypt=/dev/block/platform/soc/7824900.sdhci/by-name/metadata' in
            fstab['/data'][4].split(','), 'not S2021 FDE')
    for mount in ('/vendor/firmware_mnt','/vendor/dsp'):
        require('slotselect' in fstab[mount][4].split(','), mount)
    require(b'import /vendor/etc/init/hw/init.target.rc' in
            stock('vendor','/etc/init/hw/init.qcom.rc'), 'missing target init import')
    require(b'mount_all /vendor/etc/fstab.qcom' in stock('vendor','/etc/init/hw/init.target.rc'),
            'missing vendor mount_all')
    require(b'trigger lkm-preload-done' in stock('odm','/etc/init/lkm_pre_load.rc')
            and b'synaptics_ts.ko' in stock('odm','/etc/init/lkm_load.rc'), 'ODM loader')
    require(stock('system','/verity_key') == (ROOT/'prebuilt/verity_key').read_bytes(), 'public key mismatch')
    sizes = {'system':2899312640,'vendor':1073741824,'odm':67108864,'oem':134217728}
    with (args.report/'verity.csv').open() as f:
        for row in csv.DictReader(f):
            part = row['partition']
            if part == 'system':
                board = (ROOT/'normal/BoardConfigSystem.mk').read_text()
                require(re.findall(r'^BOARD_SYSTEMIMAGE_PARTITION_SIZE := (\d+)$', board, re.M)
                        == [row['ext4_bytes']], 'normal ext4 must leave the stock verity tail')
            image = args.dump/(part+'_b.img')
            with image.open('rb') as src:
                src.seek(int(row['table_offset']))
                table = row['dm_verity_table'].encode()
                require(src.read(len(table)) == table, 'verity metadata '+part)
            require(image.stat().st_size == sizes.pop(part) == int(row['ext4_bytes'])+int(row['tail_bytes']),
                    'partition size '+part)
    require(not sizes, 'incomplete verity list')
    print('S2021 layout, stock mount rules, FDE flags, public key and table bytes OK (no signature check)')


def product():
    normal = (ROOT/'normal/system.mk').read_text()
    board = (ROOT/'normal/BoardConfigSystem.mk').read_text()
    rc = (ROOT/'normal/init.rome_sprout.rc').read_text()
    require('TARGET_COPY_OUT_VENDOR := vendor' in board and 'TARGET_NO_KERNEL := true' in board,
            'vendor or boot separation')
    require('BOARD_VENDOR_SEPOLICY_DIRS += device/sharp/rome_sprout/normal/sepolicy' in board,
            'missing system image context input')
    labels = [line.split() for line in (ROOT/'normal/sepolicy/file_contexts').read_text().splitlines()
              if line.strip() and not line.lstrip().startswith('#')]
    folders = re.findall(r'^BOARD_ROOT_EXTRA_FOLDERS \+= (.+)$', board, re.M)
    mounts = {'/'+name for names in folders for name in names.split()}
    require(mounts == {'/durable', '/tombstones'} and len(labels) == len(mounts),
            'review SAR mount points')
    for mount in mounts:
        label = 'u:object_r:system_data_file:s0'
        require([mount, label] in labels, 'missing exact context for '+mount)
        xattr = subprocess.check_output(['debugfs', '-R', 'ea_get -f /dev/stdout '+mount+' security.selinux',
                                         str(args.dump/'system_b.img')], stderr=subprocess.DEVNULL)
        require(xattr.rstrip(b'\0') == label.encode(), 'stock mount context mismatch: '+mount)
    print('Stock SAR mount labels match /durable and /tombstones')
    for name in ('USERDATA','BOOT','VENDOR','ODM','RECOVERY','VBMETA'):
        require(f'PRODUCT_BUILD_{name}_IMAGE := false' in normal, name)
    require(':root/verity_key' not in normal and 'PRODUCT_PACKAGES += verity_key' in normal,
            'use one platform verity_key rule')
    require('PRODUCT_EXTRA_VNDK_VERSIONS += 29' in normal, 'no VNDK 29')
    require('android.hardware.audio.common@2.0-util:32' in normal, 'missing ARM32 audio utility')
    require(not re.search(r'^\s*(mount_all|insmod|setenforce|start adbd|setprop sys.usb.config)\b',rc,re.M),
            'duplicate mounts, module loading or forced USB')
    require('ro.adb.secure=0' not in normal and 'ro.adb.secure=1' in normal,
            'ADB authorization')
    for path in ('device.mk','normal/system.mk','recovery/modules.mk'):
        for file in re.findall(r'device/sharp/rome_sprout/([^: ]+):', (ROOT/path).read_text()):
            require((ROOT/file).is_file(), 'missing PRODUCT_COPY_FILES source: '+file)
    for name in ('lineage_rome_sprout.mk','lineage_rome_sprout_system.mk'):
        product = (ROOT/name).read_text()
        is_system = name.endswith('_system.mk')
        require(('recovery/modules.mk' in product) != is_system and
                ('normal/system.mk' in product) == is_system, 'mixing products')
    print('Static product separation OK (not a Kati evaluation)')


def compatibility(source):
    # Screen exact interface/instance names. This deliberately does not emulate libvintf.
    with (args.report/'hal.csv').open() as f:
        declarations = list(csv.DictReader(f))
    levels = [ET.parse(source/f'hardware/interfaces/compatibility_matrices/compatibility_matrix.{i}.xml')
              for i in range(2,6)]
    for item in levels[0].findall("hal[@optional='false']"):
        name = item.findtext('name')
        versions = {v.text for level in levels for hal in level.findall('hal')
                    if hal.findtext('name') == name for v in hal.findall('version')}
        matches = [r for r in declarations if r['name'] == name]
        for iface in item.findall('interface'):
            for instance in iface.findall('instance'):
                label = iface.findtext('name')+'/'+instance.text
                require(any(label in row['interfaces'].split('|') for row in matches), name+' '+label)
        print(name, 'stock', ','.join(r['version'] for r in matches),
              'FCM2-5 candidates', ','.join(sorted(versions)))
    mapping = (source/'system/sepolicy/private/compat/29.0/29.0.cil').read_text()
    def symbols(s):
        return set(re.findall(r'\b[\w-]+_29_0\b',s))
    refs = symbols(stock('vendor','/etc/selinux/vendor_sepolicy.cil').decode())
    pub = stock('vendor','/etc/selinux/plat_pub_versioned.cil').decode()
    declared = set(re.findall(r'\(typeattribute ([\w-]+_29_0)\)',pub))
    extra = sorted(s for s in refs-symbols(mapping) if not s.startswith('base_typeattr_'))
    print('Outside platform mapping (not a policy link failure):',len(extra),', '.join(extra))
    print('Also absent from stock public declarations:',sorted(set(extra)-declared))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dump', type=Path)
    parser.add_argument('--report', type=Path, default=ROOT.parent/'roms/s3-sh/chatgpt')
    parser.add_argument('--source', type=Path, help='optional Lineage 18.1 source root')
    args = parser.parse_args()
    product()
    layout()
    if args.source:
        compatibility(args.source)
