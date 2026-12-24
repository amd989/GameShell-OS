#!/bin/sh
# Runs in the tools container (../build.sh). Makes /out/packages/gs-kernel*.deb.
set -e
. /src/versions.env
K=$KERNEL_VERSION REL=$KERNEL_VERSION-$KERNEL_REVISION T=/work/os
mkdir -p $T /out/packages; cd /work
[ -f linux-$K.tar.xz ] || curl -fsSL -o linux-$K.tar.xz "$KERNEL_URL"
echo "$KERNEL_SHA256  linux-$K.tar.xz" | sha256sum -c --quiet

# a fresh tree whenever a patch changes; otherwise only our own files are refreshed
STAMP=$(cat /src/kernel/patches/* /src/kernel/build.sh | sha256sum | cut -c1-16)
cd $T
if [ "$(cat linux-$K/.gs-stamp 2>/dev/null)" != "$STAMP" ]; then
	rm -rf linux-$K; tar xJf ../linux-$K.tar.xz; cd linux-$K
	for p in /src/kernel/patches/*.patch; do echo "patch $(basename $p)"; patch -s -p1 < "$p"; done
	printf '\nconfig DRM_PANEL_CLOCKWORK_CPI3\n\ttristate "ClockworkPi GameShell LCD panel"\n\tdepends on OF && SPI && DRM_PANEL\n\tdepends on BACKLIGHT_CLASS_DEVICE\n' >> drivers/gpu/drm/panel/Kconfig
	echo 'obj-$(CONFIG_DRM_PANEL_CLOCKWORK_CPI3) += panel-clockwork-cpi3.o' >> drivers/gpu/drm/panel/Makefile
	printf '\nconfig BACKLIGHT_OCP8178\n\ttristate "OCP8178 1-wire backlight"\n\tdepends on GPIOLIB && BACKLIGHT_CLASS_DEVICE\n' >> drivers/video/backlight/Kconfig
	echo 'obj-$(CONFIG_BACKLIGHT_OCP8178) += ocp8178_bl.o' >> drivers/video/backlight/Makefile
	echo "$STAMP" > .gs-stamp; cd ..
fi
cd linux-$K
install -m 644 /src/kernel/drivers/panel-clockwork-cpi3.c drivers/gpu/drm/panel/
install -m 644 /src/kernel/drivers/ocp8178_bl.c drivers/video/backlight/
install -m 644 /src/kernel/dts/*.dts arch/arm/boot/dts/allwinner/
python3 /src/kernel/logo.py /src/launcher/files/usr/share/gameshell/skins/default/wallpaper/loading.png /tmp/logo.ppm
cmp -s /tmp/logo.ppm drivers/video/logo/logo_linux_clut224.ppm || cp /tmp/logo.ppm drivers/video/logo/logo_linux_clut224.ppm

M="make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- KBUILD_BUILD_USER=gameshell KBUILD_BUILD_HOST=docker -j$JOBS"
$M sunxi_defconfig >/dev/null
{ cat /src/kernel/config; echo "CONFIG_LOCALVERSION=\"-$KERNEL_REVISION\""; } > /tmp/gs.config
scripts/kconfig/merge_config.sh -m .config /tmp/gs.config >/dev/null
$M olddefconfig >/dev/null
miss=0
for o in $(grep -o '^CONFIG_[A-Za-z0-9_]*=.*' /tmp/gs.config); do
	grep -qxF "$o" .config || { echo "NOT SET: $o (have: $(grep "^${o%%=*}=" .config || echo none))"; miss=1; }
done
[ $miss = 0 ] || exit 1
$M zImage modules > /work/os/kernel.log 2>&1 || { grep -nE 'error|Error' /work/os/kernel.log | head -40; exit 1; }
grep -E 'warning:|Warning' /work/os/kernel.log | head -20 || true
[ "$(cat include/config/kernel.release)" = "$REL" ] || { echo "release is $(cat include/config/kernel.release), wanted $REL"; exit 1; }

# ---- packages: one per release, so the previous kernel can stay installed, and "gs-kernel" for the newest
V=$KERNEL_VERSION+$KERNEL_REVISION P=/tmp/pkg
rm -rf $P; mkdir -p $P/DEBIAN $P/usr/lib/gs-kernel/$REL $P/usr/share/doc/gs-kernel-$REL
$M INSTALL_MOD_PATH=$P/usr INSTALL_MOD_STRIP=1 modules_install >/dev/null
rm -f $P/usr/lib/modules/$REL/build $P/usr/lib/modules/$REL/source
cp arch/arm/boot/zImage $P/usr/lib/gs-kernel/$REL/
cp .config $P/usr/lib/gs-kernel/$REL/config
# the self-test of Settings > Speed: here, and not with the launcher, because this package is built only for a new KERNEL_REVISION
arm-linux-gnueabihf-gcc -O2 -Wall -Werror -s -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -fno-math-errno -pthread \
	-o $P/usr/lib/gs-kernel/$REL/speed-test /src/kernel/speed-test.c
chmod 755 $P/usr/lib/gs-kernel/$REL/speed-test
for d in /src/kernel/dts/*.dts; do
	n=$(basename $d .dts); case $n in *-hdmi) to=hdmi.dtb ;; *) to=lcd.dtb ;; esac
	# ("dtbs" builds only what a Makefile lists; a single file can be named directly)
	$M allwinner/$n.dtb >> /work/os/kernel.log 2>&1 || { tail -20 /work/os/kernel.log; exit 1; }
	cp arch/arm/boot/dts/allwinner/$n.dtb $P/usr/lib/gs-kernel/$REL/$to
done
{ echo "Linux $KERNEL_VERSION, GPL-2.0 with the Linux syscall note, from $KERNEL_URL"; echo "Our patches and drivers: os/kernel/ in this project's repository. speed-test is ours, GPL-3.0."; } > $P/usr/share/doc/gs-kernel-$REL/copyright
cat > $P/DEBIAN/control <<C
Package: gs-kernel-$REL
Version: $V
Architecture: armhf
Maintainer: GameShell OS
Section: kernel
Priority: optional
Depends: kmod, gs-base
Description: Linux $REL for the ClockworkPi GameShell
C
cat > $P/DEBIAN/postinst <<C
#!/bin/sh
set -e
if [ "\$1" = configure ]; then
	depmod -a $REL
	gs-kernel-install $REL
fi
C
cat > $P/DEBIAN/postrm <<C
#!/bin/sh
if [ "\$1" = remove ] || [ "\$1" = purge ]; then rm -rf /usr/lib/modules/$REL; fi
C
chmod 755 $P/DEBIAN/postinst $P/DEBIAN/postrm
rm -f /out/packages/gs-kernel-${REL}_*.deb /out/packages/gs-kernel_*.deb	# older releases stay, as in a real repository
dpkg-deb --root-owner-group -Zxz -b $P /out/packages/gs-kernel-${REL}_${V}_armhf.deb >/dev/null
rm -rf $P; mkdir -p $P/DEBIAN
cat > $P/DEBIAN/control <<C
Package: gs-kernel
Version: $V
Architecture: armhf
Maintainer: GameShell OS
Section: kernel
Priority: optional
Depends: gs-kernel-$REL
Description: newest Linux kernel for the ClockworkPi GameShell
C
dpkg-deb --root-owner-group -b $P /out/packages/gs-kernel_${V}_armhf.deb >/dev/null
ls -la /out/packages
