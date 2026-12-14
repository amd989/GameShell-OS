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
echo "GameShell OS list of games and starter, GPL-3.0." > $P/usr/share/doc/gs-games/copyright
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
Depends: python3, sudo, hostname, alsa-utils, libarchive-tools, retroarch, libretro-core-info, libretro-mgba, libretro-nestopia, libretro-gambatte$OURS
Description: GameShell OS games
 The fifteen systems of ClockworkOS 0.5 in a plain list: finds games, keeps saves, starts emulators.
C
cat > $P/DEBIAN/postinst <<'C'
#!/bin/sh
set -e
if [ "$1" = configure ]; then
	# 0.5's place for console BIOS files leads to the one on the games part. (The image makes user cpi after this.)
	if [ -d /home/cpi ] && [ ! -e /home/cpi/apps/emulators/bios ]; then
		mkdir -p /home/cpi/apps/emulators; ln -s /data/bios /home/cpi/apps/emulators/bios
		chown -h cpi:cpi /home/cpi/apps /home/cpi/apps/emulators /home/cpi/apps/emulators/bios
	fi
	systemctl enable gs-list.service gs-warm.service >/dev/null 2>&1 || true
	if [ -d /run/systemd/system ]; then
		systemctl daemon-reload
		systemctl restart gs-list.service || true
	fi
fi
C
chmod 755 $P/DEBIAN/postinst
rm -f /out/packages/gs-games_*.deb
dpkg-deb --root-owner-group -b $P /out/packages/gs-games_${GAMES_VERSION}_all.deb
