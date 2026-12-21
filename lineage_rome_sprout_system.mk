# Offline systemimage target. No boot or OTA artifacts.
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)
$(call inherit-product, device/sharp/rome_sprout/device.mk)
$(call inherit-product, device/sharp/rome_sprout/normal/system.mk)
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)

PRODUCT_NAME := lineage_rome_sprout_system
PRODUCT_DEVICE := rome_sprout
PRODUCT_BRAND := SG
PRODUCT_MODEL := S3-SH
PRODUCT_MANUFACTURER := SHARP
