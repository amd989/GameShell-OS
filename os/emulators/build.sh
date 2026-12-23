#!/bin/bash
# build.sh [name...]   Builds emulators and makes one package of each: /out/packages/gs-emu-<name>_*_armhf.deb.
# Programs that are not emulators (apps.tsv) become gs-app-<name>, so the games package and its lists leave them out.
# Those of Settings > Extras (extras.tsv) become gs-extra-<name> with the marker that says "added" (gsgames/extras.py).
# A recipe (recipes/<name>.sh) says how: build() in a fresh copy of the source, install_to() puts files into $P.
set -eo pipefail
T=arm-linux-gnueabihf
export CROSS="CC=$T-gcc CXX=$T-g++ AR=$T-ar STRIP=$T-strip -j${JOBS:-8}"
export PKG_CONFIG=$T-pkg-config DEB_HOST_ARCH=armhf LC_ALL=C.UTF-8
CPU="-mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard"
$T-gcc -o /tmp/load /src/emulators/load.c

core() { install -D -m 644 "$1" "$P/usr/lib/$T/libretro/$(basename "$1")"; }	# for RetroArch
alone() { install -D -m 755 "$1" "$P/usr/lib/gameshell/$NAME/${2:-$(basename "$1")}"; }	# a program of its own

LISTS="/src/emulators/sources.tsv /src/emulators/apps.tsv /src/emulators/extras.tsv"
one() {
	local NAME=$1 P=/tmp/pack-$1 W=/work/emu/$1 REVISION= V f KIND=gs-emu
	! grep -qP "^$NAME\t" /src/emulators/apps.tsv || KIND=gs-app
	! grep -qP "^$NAME\t" /src/emulators/extras.tsv || KIND=gs-extra
	bash /src/emulators/fetch.sh "$NAME"
	. "/src/emulators/recipes/$NAME.sh"
	rm -rf "$W/build" "$P"; cp -r "$W/source" "$W/build"; mkdir -p "$P/DEBIAN" "$P/usr/share/doc/$KIND-$NAME"
	cd "$W/build"
	for f in /src/emulators/patches/"$NAME"/*.patch; do [ ! -e "$f" ] || patch -s -p1 -F0 < "$f"; done
	build > "$W/build.log" 2>&1 || { tail -40 "$W/build.log"; echo "FAILED: $NAME, all of it in $W/build.log"; return 1; }
	install_to
	[ $KIND != gs-extra ] || { install -D -m 644 /dev/null "$P/usr/share/gameshell/extras/$NAME"; local NEEDS="gs-games${NEEDS:+, $NEEDS}"; }
	find "$P" -type f -exec sh -c 'file -b "$1" | grep -q "^ELF" && '$T'-strip --strip-unneeded "$1"' _ {} \; || true
	for f in "$P/usr/lib/$T"/libretro/*.so; do [ ! -e "$f" ] || qemu-arm -L / /tmp/load "$f"; done
	{
		echo "$NAME for GameShell OS."
		grep -hP "^$NAME\t" $LISTS | while IFS=$'\t' read -r _ part url commit license share texts out; do
			printf '\nSource: %s\nCommit: %s\nLicense: %s\nMay be passed on: %s\n' "$url" "$commit" "$license" "$share"
			[ "$out" = - ] || echo "Left out of our source archive, because we may not pass it on: ${out//|/, }"
			[ "$texts" = - ] || for f in ${texts//|/ }; do printf '\n---- %s\n' "$f"; cat "$W/source/$part/$f"; done
		done
	} > "$P/usr/share/doc/$KIND-$NAME/copyright"
	[ -z "$(ls /src/emulators/patches/"$NAME" 2>/dev/null)" ] || install -D -m 644 -t "$P/usr/share/doc/$KIND-$NAME/patches" /src/emulators/patches/"$NAME"/*.patch
	V=$(date -u -d "@$(cat "$W/source.date")" +%Y%m%d)-$REVISION
	mkdir -p /tmp/deps/debian; echo "Source: x" > /tmp/deps/debian/control
	local DEPS=$(cd /tmp/deps; find "$P/usr/lib" -type f -exec sh -c 'file -b "$1" | grep -q "^ELF"' _ {} \; -print0 | xargs -0 dpkg-shlibdeps -O -S"$P" --warnings=1 | sed -n 's/^shlibs:Depends=//p')
	[ -n "$DEPS" ] || { echo "no library dependencies found for $NAME"; return 1; }
	cat > "$P/DEBIAN/control" <<-C
		Package: $KIND-$NAME
		Version: $V
		Architecture: armhf
		Maintainer: GameShell OS
		Section: games
		Priority: optional
		Depends: $DEPS${NEEDS:+, $NEEDS}
		Homepage: $(grep -hP "^$NAME\t" $LISTS | head -1 | cut -f3)
		Description: $NAME for GameShell OS
	C
	find "$P" -type d -exec chmod 755 {} +
	mkdir -p /out/packages; rm -f /out/packages/"$KIND-$NAME"_*.deb
	dpkg-deb --root-owner-group -b "$P" "/out/packages/$KIND-${NAME}_${V}_armhf.deb" >/dev/null
	echo "$KIND-$NAME $V: $(du -sh "$P" | cut -f1)"
}
[ $# -gt 0 ] || set -- $(cat $LISTS | cut -f1 | grep -v '^#' | uniq)
for n in "$@"; do (one "$n"); done
