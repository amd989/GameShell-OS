#!/bin/sh
# Runs in the tools container (../build.sh). Makes /out/sleep/: a second boot loader (uboot.img), Crust for the chip's small
# helper processor (scp.img) and the block through which core 0 comes back (resume.img). And the package gs-sleep with
# them. GS_TWICE=1 builds a second time, to see that it comes out the same.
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

P=/tmp/gs-sleep D=/tmp/gs-sleep/usr/share/doc/gs-sleep
rm -rf $P; mkdir -p $P/DEBIAN $P/usr/lib/gs-sleep $D /out/packages
cp $O/uboot.img $O/scp.img $O/resume.img $P/usr/lib/gs-sleep/
echo $SLEEP_VERSION > $P/usr/lib/gs-sleep/release
cat > $D/copyright <<C
What the GameShell needs for deep sleep:
 uboot.img, resume.img  U-Boot $U with changes, GPL-2.0-or-later. Some of them are Samuel Holland's.
 scp.img                Crust, commit $CRUST_COMMIT, with changes, BSD-3-Clause or GPL-2.0-only.
Their sources and our changes are published with every release: https://github.com/amd989/GameShell-OS/releases
C
cat > $P/DEBIAN/control <<C
Package: gs-sleep
Version: $SLEEP_VERSION
Architecture: all
Maintainer: GameShell OS
Section: admin
Priority: optional
Description: Deep sleep for the ClockworkPi GameShell
 A second boot loader, which the one on the card starts from a file, and Crust, which keeps watch while the processor is off.
C
cat > $P/DEBIAN/postinst <<'C'
#!/bin/sh
set -e
# gs-base has it, and may come later in the same update
[ "$1" != configure ] || [ ! -x /usr/sbin/gs-sleep-install ] || gs-sleep-install
C
find $P -type d -exec chmod 755 {} +; find $P -type f -exec chmod 644 {} +; chmod 755 $P/DEBIAN/postinst
rm -f /out/packages/gs-sleep_*.deb
dpkg-deb --root-owner-group -b $P /out/packages/gs-sleep_${SLEEP_VERSION}_all.deb
