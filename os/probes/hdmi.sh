#!/bin/sh
# Run as root. With the screen: shows the plug detection. On a TV: shows what the TV offers and tries two sizes.
grep -o 'gs.video=[a-z]*' /proc/cmdline
dmesg | grep -iE 'it66121|bridge|hdmi' | tail -8
if grep -q gs.video=lcd /proc/cmdline; then
	echo "plug detection (PL11) for 30 s: plug the cable in and out"
	last=; for i in $(seq 1 60); do
		v=$(gpioget --numeric -c gpiochip0 11 2>/dev/null || gpioget gpiochip0 11); [ "$v" = "$last" ] || echo "$(date +%T) PL11=$v"; last=$v; sleep 0.5
	done
	exit
fi
for c in /sys/class/drm/card*-HDMI*; do echo "$c: $(cat $c/status)"; head -12 $c/modes; done
systemctl stop gs-test
id=$(modetest -M sun4i-drm -c 2>/dev/null | awk '/HDMI/{print $1; exit}')
for m in 1280x720 640x480; do
	echo "colour bars at $m for 10 s"; ( sleep 10; echo ) | modetest -M sun4i-drm -s $id:$m 2>&1 | tail -2
done
systemctl start gs-test
