TARGET_BOARD_PLATFORM := msm8937
TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-a
TARGET_CPU_VARIANT := generic
TARGET_CPU_ABI := arm64-v8a
TARGET_2ND_ARCH := arm
TARGET_2ND_ARCH_VARIANT := armv8-a
TARGET_2ND_CPU_VARIANT := cortex-a53
TARGET_2ND_CPU_ABI := armeabi-v7a
TARGET_2ND_CPU_ABI2 := armeabi
BOARD_SYSTEMIMAGE_PARTITION_SIZE := 2899312640
BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_BUILD_SYSTEM_ROOT_IMAGE := true
TARGET_SCREEN_DENSITY := 480

ifeq ($(TARGET_PRODUCT),lineage_rome_sprout_system)
include device/sharp/rome_sprout/normal/BoardConfigSystem.mk
else
BOARD_BOOTIMAGE_PARTITION_SIZE := 67108864
BOARD_KERNEL_BASE := 0x80000000
BOARD_KERNEL_PAGESIZE := 2048
BOARD_MKBOOTIMG_ARGS += --header_version 0 --kernel_offset 0x00008000 --ramdisk_offset 0x01000000 --second_offset 0x00f00000 --tags_offset 0x00000100
BOARD_USES_RECOVERY_AS_BOOT := true
TARGET_NO_RECOVERY := true
BOARD_KERNEL_CMDLINE := console=ttyHSL0,115200,n8 androidboot.console=ttyHSL0 androidboot.hardware=qcom msm_rtb.filter=0x237 ehci-hcd.park=3 lpm_levels.sleep_disabled=1 androidboot.bootdevice=7824900.sdhci earlycon=msm_hsl_uart,0x78B0000 androidboot.usbconfigfs=false firmware_class.path=/vendor/firmware_mnt/image loop.max_part=7

# S2021 kernel already includes all 102 DTBs.
TARGET_PREBUILT_KERNEL := device/sharp/rome_sprout/prebuilt/recovery-kernel.gz-dtb
BOARD_KERNEL_IMAGE_NAME := Image.gz-dtb
BOARD_RAMDISK_USE_LZ4 := false

# Recovery bring-up only. No distributable OTA targets yet.
AB_OTA_UPDATER := true
AB_OTA_PARTITIONS := boot system
endif
