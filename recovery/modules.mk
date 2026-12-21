# First-stage init chooses modules.load or modules.load.recovery by boot mode.
PRODUCT_COPY_FILES += \
    device/sharp/rome_sprout/prebuilt/synaptics_ts.ko:recovery/root/lib/modules/synaptics_ts.ko \
    device/sharp/rome_sprout/recovery/modules/modules.dep:recovery/root/lib/modules/modules.dep \
    device/sharp/rome_sprout/recovery/modules/modules.load:recovery/root/lib/modules/modules.load \
    device/sharp/rome_sprout/recovery/modules/modules.load:recovery/root/lib/modules/modules.load.recovery
