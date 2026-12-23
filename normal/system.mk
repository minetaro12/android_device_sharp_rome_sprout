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

# Compatibility settings for the stock Android 10 vendor software.
# product/build.prop is loaded after vendor/default.prop and vendor/build.prop.
# - persist.sys.usb.config=adb keeps the legacy USB/ADB path stable during boot;
#   mtp/ptp/rndis/midi are selectable at runtime.
# - ro.build.version.release/security_patch match the stock vendor and TEE
#   expectations (the stock Keymaster TA rejects Android 11 release values).
# - ro.vndk.lite=false makes the Android 11 platform use the VNDK 29 snapshot
#   while the vendor still advertises VNDK Lite 29.
# - ro.adb.secure=1 keeps ADB key authorization enabled.
PRODUCT_PRODUCT_PROPERTIES += \
    persist.sys.usb.config=adb \
    ro.adb.secure=1 \
    ro.build.version.release=10 \
    ro.build.version.security_patch=2020-12-01 \
    ro.vndk.lite=false

# Use the platform ETC module; the system build selects the S2021 public key.
PRODUCT_PACKAGES += verity_key

# The stock 32-bit audio/effect 2.0 implementations need the secondary ABI.
# Keep the 64-bit module selected by the platform.
PRODUCT_PACKAGES += android.hardware.audio.common@2.0-util:32

# Keep the stock SHARP framework overlay requirement
# (config_defaultModuleMetadataProvider=com.google.android.modulemetadata)
# satisfied by exposing the OEM module metadata APK to the product partition.
PRODUCT_PACKAGES += ModuleMetadataGooglePrebuilt

# Android 11 prefers the system audio policy configuration (patched in
# system/media). Use the Bluetooth Audio HAL 2.0 module ("bluetooth") so
# audio.bluetooth.default.so talks to the vendor IBluetoothAudioProvidersFactory.
PRODUCT_COPY_FILES += \
    device/sharp/rome_sprout/normal/audio/audio_policy_configuration.xml:system/etc/audio_policy_configuration.xml \
    device/sharp/rome_sprout/normal/audio/bluetooth_audio_policy_configuration.xml:system/etc/bluetooth_audio_policy_configuration.xml \
    device/sharp/rome_sprout/normal/audio/usb_audio_policy_configuration.xml:system/etc/usb_audio_policy_configuration.xml \
    device/sharp/rome_sprout/normal/audio/r_submix_audio_policy_configuration.xml:system/etc/r_submix_audio_policy_configuration.xml \
    device/sharp/rome_sprout/normal/audio/audio_policy_volumes.xml:system/etc/audio_policy_volumes.xml \
    device/sharp/rome_sprout/normal/audio/default_volume_tables.xml:system/etc/default_volume_tables.xml

# The stock Android 10 WFD HAL service is 32-bit and expects its HIDL
# interface library against the VNDK 29 libraries. Place it in the VNDK
# snapshot so the vendor namespace can resolve its dependencies correctly.
PRODUCT_COPY_FILES += \
    device/sharp/rome_sprout/prebuilt/compat/com.qualcomm.qti.wifidisplayhal@1.0.so:system/system_ext/apex/com.android.vndk.v29/lib/com.qualcomm.qti.wifidisplayhal@1.0.so

PRODUCT_COPY_FILES += \
    device/sharp/rome_sprout/normal/init.rome_sprout.rc:system/etc/init/init.rome_sprout.rc
