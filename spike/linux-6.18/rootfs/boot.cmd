gpio clear PB7
setenv dclk 6
setenv extra
if fatload mmc 0:1 0x4a000000 gs.txt; then env import -t -r 0x4a000000 ${filesize} dclk extra; fi
mw.b 0x4b000000 0x2e 1
fatwrite mmc 0:1 0x4b000000 reached-1-uboot 1
setenv bootargs console=ttyS0,115200n8 console=tty1 root=PARTUUID=4753364b-02 rootfstype=ext4 rootwait panic=10 cma=64M fbcon=font:6x8 sun4i_tcon.dclk_min_div=${dclk} drm_kms_helper.drm_fbdev_overalloc=200 ${extra}
fatload mmc 0:1 0x42000000 zImage
fatload mmc 0:1 0x43000000 sun8i-r16-clockworkpi-cpi3.dtb
fatwrite mmc 0:1 0x4b000000 reached-2-loaded 1
bootz 0x42000000 - 0x43000000
fatwrite mmc 0:1 0x4b000000 reached-3-kernel-refused 1
