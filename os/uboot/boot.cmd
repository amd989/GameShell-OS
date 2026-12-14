# Which kernel to start. The system's side of this is os/base/gsbase/bootstate.py.
# kernel/new is the newest one, kernel/prev the one before. try1 and try2 count the starts of "new" that the
# system has not confirmed yet: after two of those, "prev" it is.
gpio clear PB7
test -n "${devtype}" || setenv devtype mmc
test -n "${devnum}" || setenv devnum 0
setenv part ${devtype} ${devnum}:1
setenv kernel new
setenv dclk
setenv extra
setenv video
if load ${part} ${scriptaddr} gs.txt; then env import -t -r ${scriptaddr} ${filesize} kernel dclk extra video; fi
test -n "${dclk}" || setenv dclk 6
mw.b ${scriptaddr} 0x2e 1

setenv use new
if test "${kernel}" = prev || test -e ${part} try2 || test ! -e ${part} kernel/new/zImage; then
	if test -e ${part} kernel/prev/zImage; then setenv use prev; fi
fi
if test ${use} = new; then
	if test -e ${part} try1; then setenv try try2; else setenv try try1; fi
	fatwrite ${part} ${scriptaddr} ${try} 1
fi

# The screen and the HDMI socket share their wires, so it is one or the other from power-on.
# PL11 is the socket's "something is plugged in".
setenv show lcd
if test -e ${part} kernel/${use}/hdmi.dtb; then
	gpio read plugged PL11
	if test "${video}" = hdmi; then
		setenv show hdmi
	elif test "${video}" != lcd && test "${plugged}" = 1; then
		setenv show hdmi
	fi
fi

# fsck.repair: nobody can answer questions here, and without it a damaged system part ends in a locked rescue shell
# The kernel shows its logo, and what it has to say goes to the serial port. To see it on the screen instead, write
# extra=console=tty1 loglevel=7 into gs.txt. (5: warnings. With 4 or less the kernel would leave the logo out.)
setenv bootargs console=ttyS0,115200n8 quiet loglevel=5 vt.global_cursor_default=0 fbcon=logo-pos:center fbcon=logo-count:1 root=PARTUUID=4753364b-02 rootfstype=ext4 rootwait fsck.repair=yes panic=10 cma=64M fbcon=font:6x8 sun4i_tcon.dclk_min_div=${dclk} drm_kms_helper.drm_fbdev_overalloc=200 gs.kernel=${use} gs.video=${show} ${extra}
echo "gs: kernel=${use}"
echo "gs: ${bootargs}"
echo "gs: tree=kernel/${use}/${show}.dtb"
load ${part} ${kernel_addr_r} kernel/${use}/zImage && load ${part} ${fdt_addr_r} kernel/${use}/${show}.dtb && bootz ${kernel_addr_r} - ${fdt_addr_r}
echo "gs: the kernel did not start"
sleep 3
reset
