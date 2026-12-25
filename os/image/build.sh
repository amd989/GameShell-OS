#!/bin/sh
# Runs in the privileged tools container (../build.sh). Makes /out/gameshell-os.img.xz.
set -e -o pipefail
export DEBIAN_FRONTEND=noninteractive
. /src/versions.env
R=/work/os/rootfs W=/work/os/img B=/work/os/bootpart C=/work/cache
REL=$KERNEL_VERSION-$KERNEL_REVISION V=$KERNEL_VERSION+$KERNEL_REVISION
T0=$(date +%s); T=$T0; took() { N=$(date +%s); echo "== $1: $((N - T)) s"; T=$N; }
# let this machine run the image's ARM programs while it is put together; undone at the end
mount -t binfmt_misc none /proc/sys/fs/binfmt_misc 2>/dev/null || true
BF=/proc/sys/fs/binfmt_misc/qemu-arm
if [ ! -e $BF ]; then
	cat /usr/lib/binfmt.d/qemu-arm.conf > /proc/sys/fs/binfmt_misc/register
	trap 'echo -1 > $BF' EXIT
fi
arch-test armhf >/dev/null
rm -rf $R $W $B; mkdir -p $W $B $C/debs

# ---- part 2: Debian, then our packages on top
# ours and U-Boot, read from Windows' disk first: once the disk cache fills the machine's memory, reading from there can fail
cp -r /out/uboot /tmp/; ls /tmp/uboot/boot.scr /tmp/uboot/u-boot-sunxi-with-spl.bin >/dev/null
mkdir -p /tmp/p; cp /out/packages/gs-base_${BASE_VERSION}_all.deb /out/packages/gs-games_${GAMES_VERSION}_all.deb /out/packages/gs-launcher_${LAUNCHER_VERSION}_all.deb \
	/out/packages/gs-emu-*.deb /out/packages/gs-apps_${APPS_VERSION}_all.deb /out/packages/gs-app-*.deb /out/packages/gs-release_*_all.deb \
	/out/packages/gs-kernel-${REL}_${V}_armhf.deb /out/packages/gs-kernel_${V}_armhf.deb /out/packages/gs-sleep_${SLEEP_VERSION}_all.deb /tmp/p/
OURS=$(ls /tmp/p/*.deb)
EMULATORS=$(dpkg-deb -f /tmp/p/gs-games_${GAMES_VERSION}_all.deb Recommends | tr -d ,)		# may be removed by the player, so no package insists on them
PKGS="systemd-sysv,udev,dbus,kmod,libpam-systemd,wpasupplicant,rfkill,iproute2,procps,less,nano,ca-certificates,\
alsa-utils,kmscube,libdrm-tests,libgl1-mesa-dri,bluez,systemd-timesyncd,i2c-tools,gpiod"
# what our packages need from Debian, as one package that is there only while it is installed
mkdir -p /tmp/deps/DEBIAN
for f in $OURS; do dpkg-deb -f $f Pre-Depends; echo; dpkg-deb -f $f Depends; echo; done | tr , '\n' | sed 's/^ *//; s/ *$//' | grep -v -e '^gs-' -e '^$' | sort -u > /tmp/deps/list
printf 'Package: gs-image-deps\nVersion: 1\nArchitecture: all\nMaintainer: GameShell OS\nDepends: %s\nDescription: build only\n' "$(paste -sd, /tmp/deps/list | sed 's/,/, /g')" > /tmp/deps/DEBIAN/control
dpkg-deb --root-owner-group -b /tmp/deps /tmp/gs-image-deps.deb >/dev/null
# Debian's part is kept between builds (in $C) for as long as Debian's lists, this part of the script and what our packages ask for stay the same
KEY=$({ mmdebstrap --version; sed -n '/^PKGS=/,/^took debian/p' /src/image/build.sh; cat /src/base/files/etc/dpkg/dpkg.cfg.d/gameshell /tmp/deps/DEBIAN/control; echo "$EMULATORS"
	for u in http://deb.debian.org/debian/dists/trixie http://deb.debian.org/debian/dists/trixie-updates http://security.debian.org/debian-security/dists/trixie-security; do
		curl -fsS $u/InRelease | grep 'binary-armhf/Packages.xz$'; done; } | sha256sum | cut -c1-16)
if [ ! -d $C/debian-$KEY ]; then
	rm -rf $C/debian-*
	# Debian's base first, then what ours need, as two installs as they were before this was kept: the system's users and groups get
	# the same numbers, and the second runs the way it did after mmdebstrap (no policy-rc.d, /run as the first left it).
	# Downloads are kept in $C/debs; eatmydata spares dpkg the waits for the disk, which are slow through qemu.
	# dpkg.cfg.d/gameshell: which files of a package are not wanted; gs-base owns it from there on.
	mkdir -p /tmp/bin; printf '#!/bin/sh\necho arm-linux-gnueabihf\n' > /tmp/bin/dpkg-architecture; chmod +x /tmp/bin/dpkg-architecture	# all eatmydata's hook asks it
	PATH=/tmp/bin:$PATH mmdebstrap --arch=armhf --variant=minbase --mode=root --include="$PKGS" --skip=download/empty,essential/unlink \
		--setup-hook="mkdir -p \"\$1/var/cache/apt/archives\" && mount --bind $C/debs \"\$1/var/cache/apt/archives\"" \
		--customize-hook='cp /src/base/files/etc/dpkg/dpkg.cfg.d/gameshell "$1/etc/dpkg/dpkg.cfg.d/"; cp /tmp/gs-image-deps.deb "$1/tmp/"; rm -rf "$1"/run/*; mv "$1/usr/sbin/policy-rc.d" /tmp/' \
		--customize-hook="chroot \"\$1\" apt-get -qq install -y --no-install-recommends /tmp/gs-image-deps.deb $(printf '%s\n' $EMULATORS | grep -v '^gs-' | paste -sd' ') > /work/os/debian-apt.log 2>&1 || { tail -30 /work/os/debian-apt.log; exit 1; }" \
		--customize-hook='mv /tmp/policy-rc.d "$1/usr/sbin/"; chroot "$1" dpkg --purge gs-image-deps; rm "$1/tmp/gs-image-deps.deb"' --skip=cleanup/run \
		--hook-dir=/usr/share/mmdebstrap/hooks/eatmydata --customize-hook='umount "$1/var/cache/apt/archives"' \
		--dpkgopt='path-exclude=/usr/share/man/*' --dpkgopt='path-exclude=/usr/share/locale/*' \
		--dpkgopt='path-exclude=/usr/share/doc/*' --dpkgopt='path-include=/usr/share/doc/*/copyright' \
		--dpkgopt='path-include=/usr/share/doc/gs-*/*' \
		trixie $C/debian-new \
		"deb http://deb.debian.org/debian trixie main contrib non-free-firmware" \
		"deb http://deb.debian.org/debian trixie-updates main contrib non-free-firmware" \
		"deb http://security.debian.org/debian-security trixie-security main contrib non-free-firmware"
	mv $C/debian-new $C/debian-$KEY
	# keep only the downloads that are in use
	dpkg-query --admindir=$C/debian-$KEY/var/lib/dpkg -W -f '${Package}_${Version}_${Architecture}.deb\n' | sed 's/:/%3a/' > /tmp/deps/used
	for f in $C/debs/*.deb; do grep -qxF "${f##*/}" /tmp/deps/used || rm "$f"; done
fi
cp -a $C/debian-$KEY $R
took debian

echo gameshell > $R/etc/hostname
printf '127.0.0.1 localhost\n127.0.1.1 gameshell\n' > $R/etc/hosts
printf 'PARTUUID=4753364b-02 / ext4 defaults,noatime 0 1\nPARTUUID=4753364b-01 /boot vfat defaults,umask=022,flush,nofail 0 2\n' > $R/etc/fstab
cp -r /tmp/p $R/tmp/
# all they need is there already, so apt needs no lists
chroot $R sh -c "apt-get -qq install -y --no-install-recommends /tmp/p/*.deb $EMULATORS" > /work/os/image-apt.log 2>&1 || { tail -30 /work/os/image-apt.log; exit 1; }
grep -iE '^(gs-|warning|error)' /work/os/image-apt.log || true
chroot $R ldconfig		# as Debian's part ended without eatmydata
# what of Debian is on the card, and where each one's source is kept (published with every release)
{ echo 'Source of each: https://snapshot.debian.org/package/<source>/<source version>/'
  chroot $R dpkg-query -W -f '${Package} ${Version} ${source:Package} ${source:Version}\n' | grep -v '^gs-' | sort; } > /out/debian-packages.txt
rm -rf $R/tmp/p
mkdir -p $R/var/lib/gameshell/packages; cp /tmp/p/gs-emu-*.deb $R/var/lib/gameshell/packages/		# 13 MB: an emulator that was removed can be brought back, also without Wi-Fi
took ours

chroot $R groupadd -f netdev
chroot $R useradd -m -s /bin/bash -G sudo,audio,video,render,input,netdev cpi		# no password: keys only
ln -s /data/games $R/home/cpi/games; ln -s /data/music $R/home/cpi/music; mkdir -p $R/data $R/home/cpi/apps/Menu $R/home/cpi/apps/emulators; ln -s /data/bios $R/home/cpi/apps/emulators/bios
chroot $R chown -h cpi:cpi /home/cpi/games /home/cpi/music /home/cpi/apps /home/cpi/apps/Menu /home/cpi/apps/emulators /home/cpi/apps/emulators/bios
rm -f $R/etc/ssh/ssh_host_*
chroot $R systemctl enable NetworkManager systemd-timesyncd >/dev/null 2>&1
chroot $R systemctl disable ssh >/dev/null 2>&1 || true
chroot $R systemctl mask getty@tty1.service systemd-networkd-wait-online NetworkManager-wait-online ssh.socket sshd-keygen.service >/dev/null 2>&1
rm -rf $R/var/lib/apt/lists/* $R/var/cache/apt/* $R/var/log/*.log $R/var/log/apt
: > $R/etc/machine-id; rm -f $R/var/lib/dbus/machine-id
took settings

# ---- part 1, laid out by the same code that updates it later
printf 'kernel=new\r\ndclk=6\r\nextra=\r\n' > $B/gs.txt
PYTHONPATH=/src/base python3 -c "
from pathlib import Path; from gsbase import bootstate
bootstate.install_kernel(Path('$B'), Path('$R/usr/lib/gs-kernel/$REL'), '$REL')
bootstate.install_sleep(Path('$B'), Path('$R/usr/lib/gs-sleep'), '$SLEEP_VERSION')"
cp /tmp/uboot/boot.scr $B/
sed 's/$/\r/' /src/image/README-CARD.txt > $B/README.txt
mkfs.vfat -C -n GAMESHELL $W/boot.img $((256 * 1024)) >/dev/null
mcopy -s -i $W/boot.img $B/* ::/

# ---- the card: U-Boot at 8 KiB, part 1, part 2 made in place. The first start adds part 3.
I=$W/gameshell-os.img
truncate -s $((1 + 256 + 4096))M $I
printf 'label: dos\nlabel-id: 0x4753364b\nstart=2048, size=524288, type=c\nstart=526336, size=8388608, type=83\n' | sfdisk -q $I
dd if=/tmp/uboot/u-boot-sunxi-with-spl.bin of=$I bs=1024 seek=8 conv=notrunc status=none
dd if=$W/boot.img of=$I bs=1M seek=1 conv=notrunc,sparse status=none
rm $W/boot.img
mke2fs -q -F -t ext4 -L rootfs -E offset=$((257 << 20)) -d $R $I 4096M
echo $REL > $W/release
took card
xz -T0 --memlimit-compress=40% -3 -c $I | tee /out/gameshell-os.img.xz | sha256sum | sed 's/-$/gameshell-os.img.xz/' > /out/gameshell-os.img.xz.sha256		# the same bytes with any number of threads; a few less leave memory for the rest
took xz
echo "== all: $((T - T0)) s"
du -sh $R | cut -f1; ls -la /out
