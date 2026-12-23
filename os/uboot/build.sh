#!/bin/sh
# Runs in the tools container (../build.sh). Makes /out/uboot/, and once per version a sandbox U-Boot for the tests.
set -e
. /src/versions.env
U=$UBOOT_VERSION T=/work/os
mkdir -p $T /out/uboot; cd /work
[ -f u-boot-$U.tar.gz ] || curl -fsSL -o u-boot-$U.tar.gz "$UBOOT_URL"
echo "$UBOOT_SHA256  u-boot-$U.tar.gz" | sha256sum -c --quiet

S=$T/u-boot-sandbox-$U
if [ ! -x $S/u-boot ]; then
	rm -rf $S; mkdir $S; tar xzf u-boot-$U.tar.gz -C $S --strip-components=1; cd $S
	# (no reset: the sandbox would start itself over and run the script again)
	printf 'CONFIG_FAT_WRITE=y\nCONFIG_CMD_FAT=y\n# CONFIG_SYSRESET_SANDBOX is not set\n# CONFIG_EFI_LOADER is not set\n# CONFIG_UNIT_TEST is not set\n# CONFIG_UPL is not set\n# CONFIG_CMD_UPL is not set\n' >> configs/sandbox_defconfig
	make sandbox_defconfig >/dev/null && make NO_SDL=1 -j$JOBS > $T/sandbox.log 2>&1 || { grep -n rror $T/sandbox.log | head; rm -f u-boot; exit 1; }
fi

cd $T; rm -rf u-boot-$U; tar xzf /work/u-boot-$U.tar.gz; cd u-boot-$U
cp /src/kernel/dts/sun8i-r16-clockworkpi-cpi3.dts arch/arm/dts/
echo 'dtb-$(CONFIG_MACH_SUN8I_A33) += sun8i-r16-clockworkpi-cpi3.dtb' >> arch/arm/dts/Makefile
grep -v '^#' /src/uboot/config > configs/clockworkpi-cpi3_defconfig
for p in /src/uboot/patches/*.patch; do patch -s -p1 < "$p"; done
M="make CROSS_COMPILE=arm-linux-gnueabihf- -j$JOBS"
$M clockworkpi-cpi3_defconfig >/dev/null
miss=0
for o in $(grep -o '^CONFIG_[A-Z0-9_]*=.*' /src/uboot/config) CONFIG_CMD_BOOTZ=y CONFIG_CMD_IMPORTENV=y CONFIG_CMD_GPIO=y \
	CONFIG_CMD_FAT=y CONFIG_CMD_FS_GENERIC=y CONFIG_HUSH_PARSER=y; do
	grep -qxF "$o" .config || { echo "NOT SET: $o"; miss=1; }
done
[ $miss = 0 ] || exit 1
$M > $T/uboot.log 2>&1 || { grep -nE 'rror' $T/uboot.log | head -30; exit 1; }
cp u-boot-sunxi-with-spl.bin /out/uboot/; cp .config /out/uboot/config
# a fixed time in its header: gs-base carries the script, and a package may only change together with its version
SOURCE_DATE_EPOCH=1798000000 mkimage -A arm -O linux -T script -C none -d /src/uboot/boot.cmd /out/uboot/boot.scr >/dev/null
grep -E '^(kernel|fdt)_addr_r|kernel_addr_r' include/env_default.h .config 2>/dev/null | head -3 || true
strings u-boot-sunxi-with-spl.bin | grep -m1 '^U-Boot SPL'; strings u-boot-sunxi-with-spl.bin | grep -E '^(kernel_addr_r|fdt_addr_r)=' ; ls -la /out/uboot
