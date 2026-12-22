#!/bin/sh
# sources.sh   The source of the kernel and of U-Boot as they were built, for publishing with a release: the upstream
# archives (left in /work by kernel/build.sh and uboot/build.sh) and our changes to each. The emulators' and apps'
# sources are already in /out/sources from emulators/fetch.sh. Runs in the tools container.
set -e
. /src/versions.env
mkdir -p /out/sources
for f in /work/linux-$KERNEL_VERSION.tar.xz /work/u-boot-$UBOOT_VERSION.tar.gz; do
	[ -f "$f" ] || { echo "missing $f: build the kernel and U-Boot first" >&2; exit 1; }
	cp "$f" /out/sources/
done
for part in kernel uboot; do
	V=$([ $part = kernel ] && echo $KERNEL_VERSION-$KERNEL_REVISION || echo $UBOOT_VERSION)
	rm -f /out/sources/gs-$part-changes-*.tar.xz
	tar -C /src --sort=name --owner=0 --group=0 --numeric-owner --exclude=__pycache__ \
		-cJf /out/sources/gs-$part-changes-$V.tar.xz $part
done
ls /out/sources
