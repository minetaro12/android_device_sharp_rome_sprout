# Offline system-as-root image. Normal boot must use the original SAR kernel path.
TARGET_HW_DISK_ENCRYPTION := true
TARGET_NO_KERNEL := true
TARGET_NO_BOOTLOADER := true
TARGET_NO_RECOVERY := true
TARGET_USERIMAGES_USE_EXT4 := true
# Offline ext4 payload only. Reserve the S2021 legacy verity tail separately.
# Restore the physical partition size if a future signing tool manages the tail.
BOARD_SYSTEMIMAGE_PARTITION_SIZE := 2854055936
TARGET_COPY_OUT_VENDOR := vendor
TARGET_COPY_OUT_PRODUCT := system/product
TARGET_COPY_OUT_SYSTEM_EXT := system/system_ext
BOARD_ROOT_EXTRA_FOLDERS += durable tombstones
BOARD_VNDK_VERSION := current
BOARD_PROPERTY_OVERRIDES_SPLIT_ENABLED := true
USE_XML_AUDIO_POLICY_CONF := 1
# The kernel reports the wired headset jack through EV_SW on an input device
# (there is no h2w switch or extcon node).
DEVICE_PACKAGE_OVERLAYS += device/sharp/rome_sprout/normal/overlay
BOARD_VENDOR_SEPOLICY_DIRS += device/sharp/rome_sprout/normal/sepolicy
