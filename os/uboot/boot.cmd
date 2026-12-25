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

# Deep sleep needs a newer boot loader than the one on the card, which is never touched. So this script runs twice: the
# first time it starts the new loader from a file, the second time (gs_sleep is set) it starts Crust, the small program
# that keeps watch while the processor is off, and goes on to the kernel. sleep1 and sleep2 count the starts of the new
# loader that the system has not confirmed: after two of those, the old way.
test -n "${sram}" || setenv sram 40000
test -n "${cpus}" || setenv cpus 1f01c00
test -n "${dog}" || setenv dog 1c20ca0
setexpr dogctl ${dog} + 10
setexpr dogcfg ${dog} + 14
setexpr dogmode ${dog} + 18
setenv set sleep
test -e ${part} sleep/uboot.img || setenv set sleep.old
setenv deep
if test -n "${gs_sleep}"; then
	# the chip's watchdog again, 16 s from here: the new loader has set it to 16 s at its own start
	mw.l ${dogcfg} 1; mw.l ${dogmode} b1; mw.l ${dogctl} 14af
	setenv crust bad
	if load ${part} ${kernel_addr_r} ${set}/resume.img && iminfo ${kernel_addr_r}; then
		# where the first core goes when it wakes
		setexpr from ${kernel_addr_r} + 40
		setexpr to ${sram} + 7c00
		cp.l ${from} ${to} 100
		if cmp.l ${from} ${to} 100 && load ${part} ${kernel_addr_r} ${set}/scp.img && iminfo ${kernel_addr_r}; then
			setexpr words ${filesize} - 3d
			setexpr words ${words} / 4
			setexpr to ${sram} + 10000
			cp.l ${from} ${to} ${words}
			if cmp.l ${from} ${to} ${words}; then setenv crust ok; fi
		fi
	fi
	if test ${crust} != ok; then
		fatwrite ${part} ${scriptaddr} sleep2 1
		echo "gs: crust ${crust}"
		reset
	fi
	# the 14 places where the small processor starts: a jump to its program
	setenv at 100
	while itest ${at} < f00; do
		setexpr val 10000 - ${at}
		setexpr val ${val} / 4
		setexpr where ${sram} + ${at}
		mw.l ${where} ${val}
		setexpr at ${at} + 100
	done
	mw.l ${cpus} 1
	setenv deep "clk_ignore_unused gs.sleep=${gs_sleep}"
elif test -e ${part} ${set}/uboot.img && test -e ${part} ${set}/scp.img && test -e ${part} ${set}/resume.img && test ! -e ${part} sleep2; then
	if test -e ${part} sleep1; then setenv try sleep2; else setenv try sleep1; fi
	fatwrite ${part} ${scriptaddr} ${try} 1
	if test -e ${part} ${try} && load ${part} ${kernel_addr_r} ${set}/uboot.img && iminfo ${kernel_addr_r}; then
		mw.l ${dogcfg} 1; mw.l ${dogmode} b1; mw.l ${dogctl} 14af
		setenv autostart yes
		bootm ${kernel_addr_r}
		# still here: it was not accepted
		setenv autostart no
		mw.l ${dogmode} 0
	fi
fi

setenv use new
if test "${kernel}" = prev || test -e ${part} try2 || test ! -e ${part} kernel/new/zImage; then
	if test -e ${part} kernel/prev/zImage; then setenv use prev; fi
fi
if test ${use} = new && test -z "${gs_sleep}"; then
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
setenv bootargs console=ttyS0,115200n8 quiet loglevel=5 vt.global_cursor_default=0 fbcon=logo-pos:center fbcon=logo-count:1 root=PARTUUID=4753364b-02 rootfstype=ext4 rootwait fsck.repair=yes panic=10 cma=64M fbcon=font:6x8 sun4i_tcon.dclk_min_div=${dclk} drm_kms_helper.drm_fbdev_overalloc=200 gs.kernel=${use} gs.video=${show} ${deep} ${extra}
echo "gs: kernel=${use}"
echo "gs: ${bootargs}"
echo "gs: tree=kernel/${use}/${show}.dtb"
load ${part} ${kernel_addr_r} kernel/${use}/zImage && load ${part} ${fdt_addr_r} kernel/${use}/${show}.dtb && mw.l ${dogmode} 0 && bootz ${kernel_addr_r} - ${fdt_addr_r}
echo "gs: the kernel did not start"
sleep 3
reset
