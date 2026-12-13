#!/bin/sh
# sleep.sh [times]   Sleeps and wakes by the clock. Run as root, with Wi-Fi connected. Best started so that it outlives SSH:
#   systemd-run --unit=sleep-probe -p StandardOutput=file:/var/log/sleep.log sh /home/cpi/sleep.sh
# Restarts the device if the network does not come back. "sleep.sh button" sleeps until the power button is pressed.
gw=$(ip route | awk '/^default/{print $3; exit}')
net() { python3 -c "import socket,sys; s=socket.socket(); s.settimeout(1); r=s.connect_ex(('$gw', 53)); sys.exit(r not in (0, 111))" 2>/dev/null; }	# an answer or a refusal
ok() {	# everything back?
	t0=$(date +%s); n=; k=
	while [ $(($(date +%s) - t0)) -lt 60 ]; do
		[ -n "$k" ] || { grep -ql 4242 /sys/bus/usb/devices/*/idVendor 2>/dev/null && k=$(($(date +%s) - t0)); }
		[ -n "$n" ] || { net && n=$(($(date +%s) - t0)); }
		[ -n "$n" ] && [ -n "$k" ] && break; sleep 0.3
	done
	echo "  keypad back after ${k:-NEVER} s, network after ${n:-NEVER} s, backlight $(cat /sys/class/backlight/*/actual_brightness), $(($(cat /sys/class/thermal/thermal_zone0/temp) / 1000)) °C"
	timeout 5 speaker-test -D plughw:0 -c 2 -t sine -l 1 >/dev/null 2>&1; aplay -l >/dev/null 2>&1 && echo "  sound card there"
	[ -n "$n" ] || { echo "  network gone: restarting"; sync; systemctl reboot; exit 1; }
}
net || { echo "no network to begin with"; exit 1; }
if [ "$1" = button ]; then
	systemd-inhibit --what=handle-power-key sh -c 'echo freeze > /sys/power/state; sleep 3'; ok; exit
fi
for i in $(seq 1 ${1:-10}); do
	echo "sleep $i"; a=$(date +%s); rtcwake -m freeze -s 20 >/dev/null 2>&1 || echo "  rtcwake failed"; echo "  $(($(date +%s) - a)) s in all"; ok
done
dmesg | grep -iE 'error|fail|WARNING|timed out' | tail -8
echo done
