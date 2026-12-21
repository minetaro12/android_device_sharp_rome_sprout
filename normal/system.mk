# Keep the S2021 vendor, ODM and OEM images. Their rc files and fstab remain
# authoritative. Never install a second /fstab.qcom or Recovery USB actions.
PRODUCT_BUILD_SYSTEM_IMAGE := true
PRODUCT_BUILD_BOOT_IMAGE := false
PRODUCT_BUILD_RECOVERY_IMAGE := false
PRODUCT_BUILD_RAMDISK_IMAGE := false
PRODUCT_BUILD_USERDATA_IMAGE := false
PRODUCT_BUILD_VENDOR_IMAGE := false
PRODUCT_BUILD_ODM_IMAGE := false
PRODUCT_BUILD_PRODUCT_IMAGE := false
PRODUCT_BUILD_SYSTEM_EXT_IMAGE := false
PRODUCT_BUILD_VBMETA_IMAGE := false
PRODUCT_BUILD_SUPER_PARTITION := false
PRODUCT_USE_DYNAMIC_PARTITION_SIZE := false

# API 26 launch, Android 10 VNDK Lite vendor. Include both ABI snapshots.
PRODUCT_EXTRA_VNDK_VERSIONS += 29
PRODUCT_SYSTEM_DEFAULT_PROPERTIES += \
    ro.hardware.lights=shlight \
    ro.adb.nonblocking_ffs=false

# Use the platform ETC module; the system build selects the S2021 public key.
PRODUCT_PACKAGES += verity_key

# The stock 32-bit audio/effect 2.0 implementations need the secondary ABI.
# Keep the 64-bit module selected by the platform.
PRODUCT_PACKAGES += android.hardware.audio.common@2.0-util:32

PRODUCT_COPY_FILES += \
    device/sharp/rome_sprout/normal/init.rome_sprout.rc:system/etc/init/init.rome_sprout.rc
