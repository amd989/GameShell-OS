#!/bin/sh
# Runs in the tools container (../build.sh). Makes /out/packages/gs-apps_*.deb: the programs of Home that are not
# games of a list. Debian's where Debian has them; ours (emulators/apps.tsv, built as gs-app-<name>) otherwise.
set -e
. /src/versions.env
P=/tmp/gs-apps
rm -rf $P; mkdir -p $P/DEBIAN $P/usr/share/doc/gs-apps /out/packages
echo "GameShell OS: the programs of Home that are not games of a list. Each program has its own license." > $P/usr/share/doc/gs-apps/copyright
OURS=$(awk -F'\t' '!/^#/ && NF && !seen[$1]++ {printf ", gs-app-%s", $1}' /src/emulators/apps.tsv)
cat > $P/DEBIAN/control <<C
Package: gs-apps
Version: $APPS_VERSION
Architecture: all
Maintainer: GameShell OS
Section: games
Priority: optional
Depends: chocolate-doom, freedm, love, retroarch, cage, xwayland, cog, wlr-randr$OURS
Description: GameShell OS programs of Home
 Cave Story, FreeDM, ChocoDM, TIC-80, Love2D, the indie games and the utils of ClockworkOS 0.5.
C
find $P -type d -exec chmod 755 {} +
rm -f /out/packages/gs-apps_*.deb
dpkg-deb --root-owner-group -b $P /out/packages/gs-apps_${APPS_VERSION}_all.deb >/dev/null
echo "gs-apps $APPS_VERSION"
