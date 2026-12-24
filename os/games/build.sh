#!/bin/sh
# Runs in the tools container (../build.sh). Makes /out/packages/gs-games_*.deb from games/.
set -e
. /src/versions.env
P=/tmp/gs-games
rm -rf $P; mkdir -p $P/DEBIAN $P/usr/lib/python3/dist-packages/gsgames $P/usr/share/doc/gs-games /out/packages
cp -r /src/games/files/. $P/
cp /src/games/gsgames/*.py $P/usr/lib/python3/dist-packages/gsgames/
find $P -type d -exec chmod 755 {} +; find $P -type f -exec chmod 644 {} +
chmod 755 $P/usr/bin/*
{ echo "GameShell OS list of games and starter, GPL-3.0."; echo "RetroArch's picture effects in /usr/share/gameshell/shaders/shaders: https://github.com/libretro/glsl-shaders,"; echo "commit 69d34290a8bb300764b7fcf4171c820874c6e09a, public domain or GPL-2.0-or-later, as each file says."; } > $P/usr/share/doc/gs-games/copyright
echo /etc/asound.conf > $P/DEBIAN/conffiles
# every emulator we build, as listed in emulators/sources.tsv
OURS=$([ ! -f /src/emulators/sources.tsv ] || awk -F'\t' '!/^#/ && NF && !seen[$1]++ {printf ", gs-emu-%s", $1}' /src/emulators/sources.tsv)
cat > $P/DEBIAN/control <<C
Package: gs-games
Version: $GAMES_VERSION
Architecture: all
Maintainer: GameShell OS
Section: games
Priority: optional
Depends: python3, python-is-python3, python3-pygame, sudo, hostname, alsa-utils, libarchive-tools, retroarch, libretro-core-info
Recommends: libretro-mgba, libretro-nestopia, libretro-gambatte$OURS
Description: GameShell OS games
 The fifteen systems of ClockworkOS 0.5 in a plain list: finds games, keeps saves, starts emulators.
C
cp /src/games/postinst $P/DEBIAN/postinst
chmod 755 $P/DEBIAN/postinst
printf '#!/bin/sh\nrm -rf %s\n' "/usr/lib/python3/dist-packages/gsgames/__pycache__" > $P/DEBIAN/prerm; chmod 755 $P/DEBIAN/prerm		# what Python stored there
rm -f /out/packages/gs-games_*.deb
dpkg-deb --root-owner-group -b $P /out/packages/gs-games_${GAMES_VERSION}_all.deb
