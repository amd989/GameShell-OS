#!/bin/sh
# sources.sh   The source of the kernel, of U-Boot and of Crust as they were built, for publishing with a release: the upstream
# archives (left in /work by kernel/build.sh and uboot/build.sh) and our changes to each. The emulators' and apps'
# sources are already in /out/sources from emulators/fetch.sh. Runs in the tools container.
set -e
. /src/versions.env
mkdir -p /out/sources
# on GitHub the kernel is built on another machine, or taken from the last release: then its archive is fetched here
get() {	# get <file> <address> <sha256>
	[ -f "$1" ] || curl -fsSL -o "$1" "$2"
	echo "$3  $1" | sha256sum -c --quiet - || { echo "$1 is not the pinned archive" >&2; exit 1; }
	cp "$1" /out/sources/
}
get /work/linux-$KERNEL_VERSION.tar.xz "$KERNEL_URL" "$KERNEL_SHA256"
get /work/u-boot-$UBOOT_VERSION.tar.gz "$UBOOT_URL" "$UBOOT_SHA256"
get /work/crust-$CRUST_COMMIT.tar.gz "$CRUST_URL" "$CRUST_SHA256"
for part in kernel uboot sleep; do
	case $part in
	kernel) V=$KERNEL_VERSION-$KERNEL_REVISION FILES=kernel ;;
	uboot) V=$UBOOT_VERSION FILES=uboot ;;
	sleep) V=$SLEEP_VERSION FILES="sleep uboot kernel/dts" ;;	# its boot loader is made from these as well
	esac
	# a kernel or gs-sleep taken from the last release came with the changes it was built from: those stay
	[ $part = uboot ] || [ ! -f /out/sources/gs-$part-changes-$V.tar.xz ] || continue
	rm -f /out/sources/gs-$part-changes-*.tar.xz
	tar -C /src --sort=name --owner=0 --group=0 --numeric-owner --exclude=__pycache__ \
		-cJf /out/sources/gs-$part-changes-$V.tar.xz $FILES
done
ls /out/sources
