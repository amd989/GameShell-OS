#!/bin/sh
# Runs in the tools container (../build.sh). Makes /out/sleep/: a second boot loader (uboot.img), Crust for the chip's small
# helper processor (scp.img) and the block through which core 0 comes back (resume.img). GS_TWICE=1 builds a second time, to
# see that it comes out the same.
set -e
. /src/versions.env
U=$UBOOT_VERSION O=/out/sleep T=/work/os/sleep
export SOURCE_DATE_EPOCH=1798000000		# no time of today in them: a version is one set of files
mkdir -p $T $O; cd /work
get() {	# get <file> <address> <sha256>
	[ -f $1 ] || curl -fsSL -o $1 "$2"
	echo "$3  $1" | sha256sum -c --quiet
}
get u-boot-$U.tar.gz "$UBOOT_URL" $UBOOT_SHA256
get crust-$CRUST_COMMIT.tar.gz "$CRUST_URL" $CRUST_SHA256

build() {	# build <folder for the results>
	rm -rf $T/uboot $T/crust; mkdir -p $T/uboot $T/crust $1
	cd $T/uboot; tar xzf /work/u-boot-$U.tar.gz --strip-components=1
	cp /src/kernel/dts/sun8i-r16-clockworkpi-cpi3.dts arch/arm/dts/
	echo 'dtb-$(CONFIG_MACH_SUN8I_A33) += sun8i-r16-clockworkpi-cpi3.dtb' >> arch/arm/dts/Makefile
	{ cat /src/uboot/config /src/sleep/config; echo "CONFIG_PREBOOT=\"setenv gs_sleep $SLEEP_VERSION\""; } | grep -v '^#' > configs/gs-sleep_defconfig
	for p in /src/uboot/patches/*.patch /src/sleep/uboot/*.patch; do patch -s -p1 < "$p"; done
	M="make CROSS_COMPILE=arm-linux-gnueabihf- -j$JOBS"
	$M gs-sleep_defconfig >/dev/null
	miss=0
	while read -r o; do grep -qxF "$o" .config || { echo "NOT SET: $o"; miss=1; }; done <<-C
		$(grep -h '^CONFIG_' /src/uboot/config /src/sleep/config)
		CONFIG_PREBOOT="setenv gs_sleep $SLEEP_VERSION"
		CONFIG_CMD_IMI=y
		CONFIG_CMD_BOOTZ=y
		CONFIG_CMD_FAT=y
		CONFIG_CMD_GPIO=y
	C
	[ $miss = 0 ] || exit 1
	$M > $T/uboot.log 2>&1 || { grep -nE 'rror' $T/uboot.log | head -30; exit 1; }
	mkimage -A arm -O u-boot -T standalone -C none -a 0x4a000000 -e 0x4a000000 -n "gs-sleep $SLEEP_VERSION" -d u-boot-dtb.bin $1/uboot.img >/dev/null
	arm-linux-gnueabihf-nm u-boot > $1/uboot.sym

	entry=$(sed -n 's/^\([0-9a-f]*\) . psci_cpu_entry$/\1/p' $1/uboot.sym)
	sed "s/ENTRY/0x$entry/" /src/sleep/resume.S > $T/resume.S
	arm-linux-gnueabihf-gcc -march=armv7-a+fp -c -o $T/resume.o $T/resume.S
	arm-linux-gnueabihf-objcopy -O binary -j .text $T/resume.o $T/resume.bin
	tools/mkimage -B 0x400 -T sunxi_egon -d $T/resume.bin $T/resume.egon >/dev/null
	mkimage -A arm -O u-boot -T firmware -C none -n resume -d $T/resume.egon $1/resume.img >/dev/null

	cd $T/crust; tar xzf /work/crust-$CRUST_COMMIT.tar.gz --strip-components=1
	for p in /src/sleep/crust/*.patch; do patch -s -p1 < "$p"; done
	cp /src/sleep/crust/config configs/gameshell_defconfig
	M="make CROSS_COMPILE=or1k-elf- -j$JOBS"
	$M gameshell_defconfig >/dev/null 2>&1
	$M scp > $T/crust.log 2>&1 || { tail -30 $T/crust.log; exit 1; }
	cp .config $1/crust.config
	mkimage -A or1k -O u-boot -T firmware -C none -n crust -d build/scp/scp.bin $1/scp.img >/dev/null
}
rm -rf $O/twice; build $O
[ -z "$GS_TWICE" ] || build $O/twice
ls -la $O
