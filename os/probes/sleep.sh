#!/bin/sh
# Sleep and wake ten times by the clock, then once with the power button. Run as root, with Wi-Fi connected.
ok() {	# everything back?
	t=0; while [ $t -lt 10 ]; do
		grep -q up /sys/class/net/wlan0/operstate && grep -ql 4242 /sys/bus/usb/devices/*/idVendor && break
		sleep 1; t=$((t + 1))
	done
	k=$(grep -l 4242 /sys/bus/usb/devices/*/idVendor >/dev/null 2>&1 && echo yes || echo NO)
	echo "  after ${t}s: wifi $(cat /sys/class/net/wlan0/operstate), keypad $k, screen $(cat /sys/class/drm/card*-Unknown*/dpms 2>/dev/null), backlight $(cat /sys/class/backlight/*/actual_brightness)"
}
cat /sys/power/state /sys/power/mem_sleep
for i in $(seq 1 ${1:-10}); do echo "sleep $i"; rtcwake -m freeze -s 20 >/dev/null 2>&1 || echo "  rtcwake failed"; ok; done
dmesg | grep -iE 'PM:|suspend|resume' | grep -iE 'fail|error|abort' | tail
echo "Now it sleeps until you press the power button. Is the picture right afterwards?"
systemd-inhibit --what=handle-power-key sh -c 'echo freeze > /sys/power/state; sleep 2'; ok
