#!/bin/sh
# Runs in the tools container (../build.sh). Makes /out/packages/gs-launcher_*.deb from launcher/.
set -e
. /src/versions.env
P=/tmp/gs-launcher L=usr/lib/python3/dist-packages
rm -rf $P; mkdir -p $P/DEBIAN $P/$L $P/usr/share/doc/gs-launcher /out/packages
cp -r /src/launcher/files/. $P/
for m in gslauncher gshelper; do (cd /src/launcher; find $m -name '*.py' | cpio -pdm --quiet $P/$L); done
find $P -type d -exec chmod 755 {} +; find $P -type f -exec chmod 644 {} +
chmod 755 $P/usr/bin/* $P/usr/sbin/*
echo $LAUNCHER_VERSION > $P/usr/share/gameshell/launcher-version
{ echo "GameShell OS launcher, GPL-3.0. Pictures and translations from ClockworkPi's launcher, GPL-3.0:"; echo "https://github.com/clockworkpi/launcher, commit e15f615."; echo "Icons of the extras from its D.E.O.T. edition, GPL-3.0, drawn into our grey ring: https://github.com/clockworkpi/launcher_deot, commit 0d20568."; echo "The looks D.E.O.T. and D.E.O.T. Light: from the same, the light one in our colours."; echo "Play-Bold.ttf: Copyright 2011, Jonas Hecksher, Playtypes, e-types AS (e-types.com), Reserved Font Names Play, Playtype and Playtype Sans, under the license below."; echo; cat /licenses/OFL-1.1.txt; } > $P/usr/share/doc/gs-launcher/copyright
cat > $P/DEBIAN/control <<C
Package: gs-launcher
Version: $LAUNCHER_VERSION
Architecture: all
Maintainer: GameShell OS
Section: games
Priority: optional
Depends: python3, python3-pygame, python3-dbus-fast, gs-games (>= 0.5.0), gs-apps, pipewire, wireplumber, pipewire-alsa, libspa-0.2-bluetooth, bluez, mpd, samba, shairport-sync, avahi-daemon, alsa-utils, iw, iproute2, dnsmasq-base, fonts-noto-cjk, ttf-bitstream-vera
Breaks: gs-base (<< 0.6.0)
Description: GameShell OS launcher
 The menu on the screen, with the look and the manners of ClockworkOS 0.5's, and its helper for brightness, volume,
 networks and updates.
C
cp /src/launcher/postinst $P/DEBIAN/postinst
chmod 755 $P/DEBIAN/postinst
printf '#!/bin/sh\nrm -rf %s\n' "/usr/lib/python3/dist-packages/gslauncher/__pycache__ /usr/lib/python3/dist-packages/gslauncher/pages/__pycache__ /usr/lib/python3/dist-packages/gshelper/__pycache__" > $P/DEBIAN/prerm; chmod 755 $P/DEBIAN/prerm		# what Python stored there
rm -f /out/packages/gs-launcher_*.deb
dpkg-deb --root-owner-group -b $P /out/packages/gs-launcher_${LAUNCHER_VERSION}_all.deb
