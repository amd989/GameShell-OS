#!/bin/sh
# Runs in the build container (../build.sh). Makes out/uboot/.
set -e
U=2026.07
SHA=21463d6d4498768d01fa192f6027468c04480d0daa99cd546f9a75a4d9ec353c   # GitHub's archive of tag v2026.07
export DEBIAN_FRONTEND=noninteractive
apt-get -qq update >/dev/null
apt-get -qq install -y --no-install-recommends gcc libc6-dev gcc-arm-linux-gnueabihf make bc bison flex libssl-dev \
	libgnutls28-dev uuid-dev python3 python3-dev python3-setuptools python3-pyelftools swig device-tree-compiler patch curl ca-certificates >/dev/null 2>&1
cd /work
[ -f u-boot-$U.tar.gz ] || curl -fsSL -o u-boot-$U.tar.gz https://codeload.github.com/u-boot/u-boot/tar.gz/refs/tags/v$U
echo "$SHA  u-boot-$U.tar.gz" | sha256sum -c
rm -rf u-boot-$U; tar xzf u-boot-$U.tar.gz; cd u-boot-$U
cp /src/kernel/sun8i-r16-clockworkpi-cpi3.dts arch/arm/dts/
echo 'dtb-$(CONFIG_MACH_SUN8I_A33) += sun8i-r16-clockworkpi-cpi3.dtb' >> arch/arm/dts/Makefile
grep -v '^#' /src/uboot/uboot.config > configs/clockworkpi-cpi3_defconfig
patch -p1 < /src/uboot/uboot-cpi3.patch
M="make CROSS_COMPILE=arm-linux-gnueabihf- -j$JOBS"
$M clockworkpi-cpi3_defconfig >/dev/null
for o in $(grep -o '^CONFIG_[A-Z0-9_]*=.*' /src/uboot/uboot.config) CONFIG_CMD_BOOTZ=y CONFIG_CMD_IMPORTENV=y CONFIG_CMD_GPIO=y CONFIG_CMD_FAT=y; do
	grep -qxF "$o" .config || echo "NOT SET: $o"
done
$M > /work/uboot.log 2>&1 || { grep -nE 'rror' /work/uboot.log | head -30; exit 1; }
mkdir -p /out/uboot; cp u-boot-sunxi-with-spl.bin /out/uboot/; cp .config /out/uboot/config
strings u-boot-sunxi-with-spl.bin | grep -m1 '^U-Boot SPL'
grep -E 'CONFIG_BOOTCOMMAND|CONFIG_BOOTSTD=|CONFIG_DISTRO' .config; ls -la /out/uboot
