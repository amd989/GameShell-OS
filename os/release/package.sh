#!/bin/sh
# package.sh [output folder]   Makes gs-release: the number of this build (GS_BUILD, set by GitHub; 0 on a PC) and
# the public key of packages.alejandro.md, where GameShells get their updates. Runs in the tools container.
set -e
HERE=$(dirname "$0")
[ -n "$GS_BUILD" ] || GS_BUILD=$(sed -n 's/^RELEASE_BUILD=//p' "$HERE/../versions.env")
OUT=${1:-/out/packages} P=$(mktemp -d)
mkdir -p "$P/DEBIAN" "$P/usr/share/gameshell" "$P/usr/share/keyrings" "$P/usr/share/doc/gs-release" "$OUT"
echo "$GS_BUILD" > "$P/usr/share/gameshell/build"
gpg --dearmor < "$HERE/alejandro-md.asc" > "$P/usr/share/keyrings/gameshell.gpg"
echo "GameShell OS release information, GPL-3.0. The key is Alejandro Mora's, of packages.alejandro.md." > "$P/usr/share/doc/gs-release/copyright"
find "$P" -type d -exec chmod 755 {} +; find "$P" -type f -exec chmod 644 {} +
cat > "$P/DEBIAN/control" <<C
Package: gs-release
Version: $GS_BUILD
Architecture: all
Maintainer: GameShell OS
Section: admin
Priority: optional
Description: GameShell OS release information
 The number of this build, and the key that GameShell OS updates are signed with.
C
rm -f "$OUT"/gs-release_*_all.deb
dpkg-deb --root-owner-group -b "$P" "$OUT/gs-release_${GS_BUILD}_all.deb" >/dev/null
rm -rf "$P"
