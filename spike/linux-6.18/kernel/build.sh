#!/bin/sh
# Runs in the build container (../build.sh). Makes out/kernel/.
set -e
K=6.18.67
export DEBIAN_FRONTEND=noninteractive
apt-get -qq update >/dev/null
apt-get -qq install -y --no-install-recommends gcc libc6-dev gcc-arm-linux-gnueabihf make bc bison flex \
	libssl-dev libelf-dev xz-utils cpio kmod python3 patch curl ca-certificates perl >/dev/null 2>&1
cd /work
[ -f linux-$K.tar.xz ] || curl -fsSLO https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-$K.tar.xz
curl -fsSL https://cdn.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc | grep " linux-$K.tar.xz" | sha256sum -c
if [ ! -f linux-$K/.gs-patched ]; then
	rm -rf linux-$K; tar xJf linux-$K.tar.xz; cd linux-$K
	for p in /src/kernel/*.patch; do patch -p1 < "$p"; done
	printf '\nconfig DRM_PANEL_CLOCKWORK_CPI3\n\ttristate "ClockworkPi GameShell LCD panel"\n\tdepends on OF && SPI && DRM_PANEL\n\tdepends on BACKLIGHT_CLASS_DEVICE\n' >> drivers/gpu/drm/panel/Kconfig
	echo 'obj-$(CONFIG_DRM_PANEL_CLOCKWORK_CPI3) += panel-clockwork-cpi3.o' >> drivers/gpu/drm/panel/Makefile
	printf '\nconfig BACKLIGHT_OCP8178\n\ttristate "OCP8178 1-wire backlight"\n\tdepends on GPIOLIB && BACKLIGHT_CLASS_DEVICE\n' >> drivers/video/backlight/Kconfig
	echo 'obj-$(CONFIG_BACKLIGHT_OCP8178) += ocp8178_bl.o' >> drivers/video/backlight/Makefile
	echo 'dtb-$(CONFIG_MACH_SUN8I) += sun8i-r16-clockworkpi-cpi3.dtb' >> arch/arm/boot/dts/allwinner/Makefile
	touch .gs-patched; cd ..
fi
cd linux-$K
cp /src/kernel/panel-clockwork-cpi3.c drivers/gpu/drm/panel/
cp /src/kernel/ocp8178_bl.c drivers/video/backlight/
cp /src/kernel/sun8i-r16-clockworkpi-cpi3.dts arch/arm/boot/dts/allwinner/
M="make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- -j$JOBS"
$M sunxi_defconfig >/dev/null
scripts/kconfig/merge_config.sh -m .config /src/kernel/kernel.config >/dev/null
$M olddefconfig >/dev/null
miss=0
for o in $(grep -o '^CONFIG_[A-Za-z0-9_]*=.*' /src/kernel/kernel.config); do
	grep -qxF "$o" .config || { echo "NOT SET: $o (have: $(grep "^${o%%=*}=" .config || echo none))"; miss=1; }
done
$M KCFLAGS= zImage modules allwinner/sun8i-r16-clockworkpi-cpi3.dtb > /work/kernel.log 2>&1 || { grep -nE 'error|Error' /work/kernel.log | head -40; exit 1; }
grep -E 'warning:|Warning' /work/kernel.log | head -20 || true
rm -rf /out/kernel /tmp/mod; mkdir -p /out/kernel
$M INSTALL_MOD_PATH=/tmp/mod INSTALL_MOD_STRIP=1 modules_install >/dev/null
tar -C /tmp/mod -czf /out/kernel/modules.tar.gz lib
cp arch/arm/boot/zImage arch/arm/boot/dts/allwinner/sun8i-r16-clockworkpi-cpi3.dtb /out/kernel/
cp .config /out/kernel/config; cp include/config/kernel.release /out/kernel/release
echo "kernel $(cat /out/kernel/release)"; ls -la /out/kernel
