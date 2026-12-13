#!/bin/sh
# Runs in a privileged build container (../build.sh). Makes out/gameshell-test.img.xz.
set -e
export DEBIAN_FRONTEND=noninteractive
IN=/src/rootfs R=/work/rootfs W=/work/img
apt-get -qq update >/dev/null
apt-get -qq install -y --no-install-recommends mmdebstrap qemu-user-binfmt arch-test debian-archive-keyring \
	dosfstools mtools e2fsprogs fdisk u-boot-tools ca-certificates xz-utils >/dev/null 2>&1
# let this machine run the image's ARM programs while it is put together; undone at the end
mount -t binfmt_misc none /proc/sys/fs/binfmt_misc 2>/dev/null || true
B=/proc/sys/fs/binfmt_misc/qemu-arm
if [ ! -e $B ]; then
	cat /usr/lib/binfmt.d/qemu-arm.conf > /proc/sys/fs/binfmt_misc/register
	trap 'echo -1 > $B' EXIT
fi
arch-test armhf

rm -rf $R $W; mkdir -p $W
PKGS="systemd-sysv,udev,dbus,kmod,openssh-server,sudo,network-manager,wpasupplicant,iw,wireless-regdb,rfkill,\
firmware-brcm80211,iproute2,procps,xz-utils,python3,alsa-utils,kmscube,libdrm-tests,libgl1-mesa-dri,bluez,systemd-timesyncd"
mmdebstrap --arch=armhf --variant=minbase --mode=root --include="$PKGS" \
	--dpkgopt='path-exclude=/usr/share/doc/*' --dpkgopt='path-exclude=/usr/share/man/*' --dpkgopt='path-exclude=/usr/share/locale/*' \
	trixie $R \
	"deb http://deb.debian.org/debian trixie main non-free-firmware" \
	"deb http://deb.debian.org/debian trixie-updates main non-free-firmware" \
	"deb http://security.debian.org/debian-security trixie-security main non-free-firmware"

echo gameshell > $R/etc/hostname
printf '127.0.0.1 localhost\n127.0.1.1 gameshell\n' > $R/etc/hosts
printf 'PARTUUID=4753364b-02 / ext4 defaults,noatime 0 1\nPARTUUID=4753364b-01 /boot vfat defaults,umask=022,flush,nofail 0 0\n' > $R/etc/fstab
tar -C $R/usr -xzf /out/kernel/modules.tar.gz
chroot $R depmod -a "$(cat /out/kernel/release)"
mkdir -p $R/usr/lib/firmware/updates/brcm
cp "$IN/brcmfmac43430a0-sdio.clockwork,clockworkpi-cpi3.txt" $IN/BCM4343A0.hcd $R/usr/lib/firmware/updates/brcm/
# newer GameShells carry an AP6212A (BCM43430 A1): Debian has its settings, under other boards' names
F=$R/usr/lib/firmware/brcm/brcmfmac43430-sdio
test -s $F.AP6212.txt
ln -s brcmfmac43430-sdio.AP6212.txt "$F.clockwork,clockworkpi-cpi3.txt"
# this kernel trusts the upstream signature on the Wi-Fi country rules, not Debian's
chroot $R update-alternatives --set regulatory.db /lib/firmware/regulatory.db-upstream
chroot $R useradd -m -s /bin/bash -G sudo,audio,video,render,input gs     # no password: SSH key only
echo 'gs ALL=(ALL) NOPASSWD: ALL' > $R/etc/sudoers.d/gs; chmod 440 $R/etc/sudoers.d/gs
echo 'PasswordAuthentication no' > $R/etc/ssh/sshd_config.d/gs.conf
rm -f $R/etc/ssh/ssh_host_*
install -m 755 $IN/gs-test $IN/gs-log $IN/gs-setup $R/usr/local/sbin/
cat > $R/etc/systemd/system/gs-test.service <<U
[Unit]
Description=Hardware test menu on the screen
Conflicts=getty@tty1.service
After=systemd-user-sessions.service
[Service]
ExecStart=/usr/local/sbin/gs-test
StandardInput=tty
StandardOutput=tty
StandardError=journal
TTYPath=/dev/tty1
TTYReset=yes
Environment=TERM=linux
Restart=always
RestartSec=2
[Install]
WantedBy=multi-user.target
U
cat > $R/etc/systemd/system/gs-setup.service <<U
[Unit]
Description=Wi-Fi and SSH settings from the card
RequiresMountsFor=/boot
Before=NetworkManager.service
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/gs-setup
[Install]
WantedBy=multi-user.target
U
cat > $R/etc/systemd/system/gs-log.service <<U
[Unit]
Description=Hardware log onto the card's FAT partition
RequiresMountsFor=/boot
[Service]
Type=simple
# (not ExecStartPre: that would hold up the rest of the boot)
ExecStart=/bin/sh -c "sleep 40; exec /usr/local/sbin/gs-log"
[Install]
WantedBy=multi-user.target
U
chroot $R systemctl enable gs-test gs-setup gs-log NetworkManager systemd-timesyncd >/dev/null 2>&1
chroot $R systemctl disable ssh >/dev/null 2>&1 || true
chroot $R systemctl mask getty@tty1.service systemd-networkd-wait-online NetworkManager-wait-online ssh.socket >/dev/null 2>&1
rm -rf $R/var/lib/apt/lists/* $R/var/cache/apt/*

# ---- the card: U-Boot at 8 KiB, a FAT partition, the root file system
mkimage -A arm -O linux -T script -C none -d $IN/boot.cmd $W/boot.scr >/dev/null
mkfs.vfat -C -n GAMESHELL $W/boot.img 65536 >/dev/null
mcopy -i $W/boot.img /out/kernel/zImage /out/kernel/sun8i-r16-clockworkpi-cpi3.dtb $W/boot.scr ::/
sed 's/$/\r/' $IN/README-CARD.txt > $W/README.txt; cp $IN/gs.txt $W/
mcopy -i $W/boot.img $W/README.txt $W/gs.txt ::/
MB=$(( $(du -sm $R | cut -f1) + 400 ))
mke2fs -q -t ext4 -L rootfs -d $R $W/root.img ${MB}M
I=$W/gameshell-test.img
truncate -s $((1 + 64 + MB + 1))M $I
printf 'label: dos\nlabel-id: 0x4753364b\nstart=2048, size=131072, type=c\nstart=133120, size=%d, type=83\n' $((MB * 2048)) | sfdisk -q $I
dd if=/out/uboot/u-boot-sunxi-with-spl.bin of=$I bs=1024 seek=8 conv=notrunc status=none
dd if=$W/boot.img of=$I bs=1M seek=1 conv=notrunc,sparse status=none
dd if=$W/root.img of=$I bs=1M seek=65 conv=notrunc,sparse status=none
sfdisk -l $I
xz -T4 -3 -c $I > /out/gameshell-test.img.xz
( cd /out && sha256sum gameshell-test.img.xz > gameshell-test.img.xz.sha256 ); ls -la /out
