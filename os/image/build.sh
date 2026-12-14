#!/bin/sh
# Runs in the privileged tools container (../build.sh). Makes /out/gameshell-os.img.xz.
set -e
export DEBIAN_FRONTEND=noninteractive
. /src/versions.env
R=/work/os/rootfs W=/work/os/img B=/work/os/bootpart
REL=$KERNEL_VERSION-$KERNEL_REVISION
ls /out/uboot/boot.scr /out/uboot/u-boot-sunxi-with-spl.bin >/dev/null
# let this machine run the image's ARM programs while it is put together; undone at the end
mount -t binfmt_misc none /proc/sys/fs/binfmt_misc 2>/dev/null || true
BF=/proc/sys/fs/binfmt_misc/qemu-arm
if [ ! -e $BF ]; then
	cat /usr/lib/binfmt.d/qemu-arm.conf > /proc/sys/fs/binfmt_misc/register
	trap 'echo -1 > $BF' EXIT
fi
arch-test armhf >/dev/null

rm -rf $R $W $B; mkdir -p $W $B
PKGS="systemd-sysv,udev,dbus,kmod,libpam-systemd,wpasupplicant,rfkill,iproute2,procps,less,nano,ca-certificates,\
alsa-utils,kmscube,libdrm-tests,libgl1-mesa-dri,bluez,systemd-timesyncd,i2c-tools,gpiod"
mmdebstrap --arch=armhf --variant=minbase --mode=root --include="$PKGS" \
	--dpkgopt='path-exclude=/usr/share/man/*' --dpkgopt='path-exclude=/usr/share/locale/*' \
	--dpkgopt='path-exclude=/usr/share/doc/*' --dpkgopt='path-include=/usr/share/doc/*/copyright' \
	--dpkgopt='path-include=/usr/share/doc/gs-*/*' \
	trixie $R \
	"deb http://deb.debian.org/debian trixie main contrib non-free-firmware" \
	"deb http://deb.debian.org/debian trixie-updates main contrib non-free-firmware" \
	"deb http://security.debian.org/debian-security trixie-security main contrib non-free-firmware"

echo gameshell > $R/etc/hostname
printf '127.0.0.1 localhost\n127.0.1.1 gameshell\n' > $R/etc/hosts
printf 'PARTUUID=4753364b-02 / ext4 defaults,noatime 0 1\nPARTUUID=4753364b-01 /boot vfat defaults,umask=022,flush,nofail 0 2\n' > $R/etc/fstab
V=$KERNEL_VERSION+$KERNEL_REVISION
mkdir -p $R/tmp/p; cp /out/packages/gs-base_${BASE_VERSION}_all.deb /out/packages/gs-games_${GAMES_VERSION}_all.deb /out/packages/gs-launcher_${LAUNCHER_VERSION}_all.deb /out/packages/gs-emu-*.deb /out/packages/gs-kernel-${REL}_${V}_armhf.deb /out/packages/gs-kernel_${V}_armhf.deb $R/tmp/p/
cp /src/base/files/etc/dpkg/dpkg.cfg.d/gameshell $R/etc/dpkg/dpkg.cfg.d/		# which files of a package are not wanted; gs-base owns it from here on
chroot $R apt-get -qq update
EMULATORS=$(dpkg-deb -f /out/packages/gs-games_${GAMES_VERSION}_all.deb Recommends | tr -d ,)		# may be removed by the player, so no package insists on them
chroot $R sh -c "apt-get -qq install -y --no-install-recommends /tmp/p/*.deb $EMULATORS" > /work/os/image-apt.log 2>&1 || { tail -30 /work/os/image-apt.log; exit 1; }
grep -iE '^(gs-|warning|error)' /work/os/image-apt.log || true
rm -rf $R/tmp/p
mkdir -p $R/var/lib/gameshell/packages; cp /out/packages/gs-emu-*.deb $R/var/lib/gameshell/packages/		# 13 MB: an emulator that was removed can be brought back, also without Wi-Fi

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

# ---- part 1, laid out by the same code that updates it later
printf 'kernel=new\r\ndclk=6\r\nextra=\r\n' > $B/gs.txt
PYTHONPATH=/src/base python3 -c "
from pathlib import Path; from gsbase import bootstate
bootstate.install_kernel(Path('$B'), Path('$R/usr/lib/gs-kernel/$REL'), '$REL')"
cp /out/uboot/boot.scr $B/
sed 's/$/\r/' /src/image/README-CARD.txt > $B/README.txt
mkfs.vfat -C -n GAMESHELL $W/boot.img $((256 * 1024)) >/dev/null
mcopy -s -i $W/boot.img $B/* ::/

# ---- the card: U-Boot at 8 KiB, part 1, part 2. The first start adds part 3.
mke2fs -q -t ext4 -L rootfs -d $R $W/root.img 4096M
I=$W/gameshell-os.img
truncate -s $((1 + 256 + 4096))M $I
printf 'label: dos\nlabel-id: 0x4753364b\nstart=2048, size=524288, type=c\nstart=526336, size=8388608, type=83\n' | sfdisk -q $I
dd if=/out/uboot/u-boot-sunxi-with-spl.bin of=$I bs=1024 seek=8 conv=notrunc status=none
dd if=$W/boot.img of=$I bs=1M seek=1 conv=notrunc,sparse status=none
dd if=$W/root.img of=$I bs=1M seek=257 conv=notrunc,sparse status=none
rm $W/root.img $W/boot.img
echo $REL > $W/release
xz -T4 -3 -c $I > /out/gameshell-os.img.xz
( cd /out && sha256sum gameshell-os.img.xz > gameshell-os.img.xz.sha256 )
du -sh $R | cut -f1; ls -la /out
