#!/bin/sh
# Runs in the tools container (../build.sh). Makes /out/packages/gs-base_*.deb from base/.
set -e
. /src/versions.env
P=/tmp/gs-base
rm -rf $P; mkdir -p $P/DEBIAN $P/usr/lib/python3/dist-packages/gsbase $P/usr/share/doc/gs-base /out/packages
cp -r /src/base/files/. $P/
cp /src/base/gsbase/*.py $P/usr/lib/python3/dist-packages/gsbase/
find $P -type d -exec chmod 755 {} +; find $P -type f -exec chmod 644 {} +
chmod 755 $P/usr/sbin/*; chmod 440 $P/etc/sudoers.d/*
# newer GameShells have an AP6212A (chip A1): Debian has its settings, under other boards' names
ln -s ../../brcm/brcmfmac43430-sdio.AP6212.txt "$P/usr/lib/firmware/updates/brcm/brcmfmac43430-sdio.clockwork,clockworkpi-cpi3.txt"
# U-Boot's script goes with the tools that share its folders on the card
# (72 bytes of header, then the text: one that was built before the last change would go out unseen)
tail -c +73 /out/uboot/boot.scr | cmp -s - /src/uboot/boot.cmd || { echo "boot.scr is missing or older than boot.cmd: run os/build.sh uboot first"; exit 1; }
install -D -m 644 /out/uboot/boot.scr $P/usr/lib/gs-kernel/boot.scr
echo "GameShell OS device tools, GPL-3.0. Wi-Fi settings (NVRAM) as linux-firmware ships them, GPL-2.0." > $P/usr/share/doc/gs-base/copyright
# our dpkg settings are no settings file: one would wait as .dpkg-new until gs-base is set up, and love waits for them
(cd $P; find etc -type f ! -path etc/dpkg/dpkg.cfg.d/gameshell | LC_ALL=C sort | sed 's#^#/#') > $P/DEBIAN/conffiles
cat > $P/DEBIAN/control <<C
Package: gs-base
Version: $BASE_VERSION
Architecture: all
Maintainer: GameShell OS
Section: admin
Priority: optional
Depends: python3, exfatprogs, dosfstools, e2fsprogs, fdisk, sudo, openssh-server, openssh-client, network-manager, iw, wireless-regdb, firmware-brcm80211, systemd-zram-generator, alsa-utils, gs-games, gs-launcher, gs-release, gs-sleep
Description: GameShell OS device tools
 Card setup, kernel switching, Wi-Fi and SSH from the card, self-check.
C
UNITS=$(cd $P/usr/lib/systemd/system; grep -l '^\[Install\]' *.service | tr '\n' ' ')
cat > $P/DEBIAN/postinst <<C
#!/bin/sh
set -e
if [ "\$1" = configure ]; then
	python3 -m compileall -q /usr/lib/python3/dist-packages/gsbase || true
	# our kernel trusts the upstream signature on the Wi-Fi country rules, not Debian's
	update-alternatives --set regulatory.db /lib/firmware/regulatory.db-upstream >/dev/null
	python3 -c "from gsbase import bootstate; bootstate.main_script(); bootstate.main_sleep()"
	systemctl enable $UNITS >/dev/null 2>&1 || true
	rm -f /etc/systemd/system/multi-user.target.wants/gs-test.service	# up to 0.1.7 it was the program on the screen
	! mountpoint -q /data || mkdir -p /data/skins || true	# shared by TinyCloud; a card made before 0.3.9 has none until it starts again
	[ ! -d /run/systemd/system ] || { systemctl daemon-reload; systemctl start gs-sound.service || true; }
fi
C
chmod 755 $P/DEBIAN/postinst
printf '#!/bin/sh\nrm -rf %s\n' "/usr/lib/python3/dist-packages/gsbase/__pycache__" > $P/DEBIAN/prerm; chmod 755 $P/DEBIAN/prerm		# what Python stored there
rm -f /out/packages/gs-base_*.deb
dpkg-deb --root-owner-group -b $P /out/packages/gs-base_${BASE_VERSION}_all.deb
