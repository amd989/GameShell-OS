#!/bin/sh
# browser.sh [drm|wl|chromium] [seconds]   One of GSPLauncher's games (github.com/pleft/GSP, MIT) without a desktop.
# drm: cog (WPE WebKit) straight on the screen, wl: cog inside cage, chromium: Chromium inside cage. Run as root.
B=${1:-wl}; S=${2:-120}; P=cog; [ $B = chromium ] && P=chromium
apt-get install -y -qq --no-install-recommends git cage grim $P gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-alsa >/dev/null || exit 1
[ -d /tmp/GSP ] || git clone -q --depth 1 https://github.com/pleft/GSP /tmp/GSP || exit 1
chmod -R a+rX /tmp/GSP; cd /tmp/GSP; python3 -m http.server 8033 --bind 127.0.0.1 >/dev/null 2>/tmp/browser-web.log & W=$!
# the login puts cog in a session of its own, which outlives the service, and a second cog would hand its page to the first
trap 'kill $W; systemctl stop browser-probe 2>/dev/null; pkill -u cpi -x cog; systemctl start gs-test' EXIT
GAME=${GAME:-GSPGames/breakout/}; U=http://127.0.0.1:8033/$GAME
# the page counts its pictures and tells our web server every 5 s, whose log then shows "frames-a-second-57"
grep -q frames-a-second $GAME/index.html || sed -i 's|</body>|<script>n=0;(function f(){n++;requestAnimationFrame(f)})();setInterval(function(){new Image().src="/frames-a-second-"+n/5;n=0},5000)</script></body>|' $GAME/index.html
systemctl stop gs-test; rm -f /tmp/browser.log /tmp/browser.png
case $B in
drm) set -- cog --platform=drm "$U" ;;
wl) set -- cage -- cog --platform=wl "$U" ;;
*) set -- cage -- chromium --kiosk --ozone-platform=wayland --no-first-run "$U" ;;
esac
# A login gets the right to set wake-up alarms, and WebKit's sandbox refuses to start with any such right: setpriv drops it.
systemd-run --unit=browser-probe --collect --quiet -p User=cpi -p PAMName=login -p TTYPath=/dev/tty1 -p RuntimeMaxSec=$S \
	-p "Environment=XDG_RUNTIME_DIR=/run/user/1000" -p StandardOutput=file:/tmp/browser.log -p StandardError=file:/tmp/browser.log setpriv --ambient-caps=-all --inh-caps=-all "$@"
# The kernel counts no memory per service, so add up each program's fair share.
most=0; i=0
while systemctl is-active -q browser-probe; do
	m=0; for p in $(pgrep -u cpi -f 'cog|WPE|chromium|cage|bwrap|dbus-proxy'); do
		k=$(awk '/^Pss:/{print $2}' /proc/$p/smaps_rollup 2>/dev/null); m=$((m + ${k:-0})); done
	m=$((m / 1024)); [ $m -gt $most ] && most=$m
	i=$((i + 1)); [ $i = 10 ] && sudo -u cpi XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim /tmp/browser.png 2>/dev/null
	echo "$m MB, free $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) MB, $(($(cat /sys/class/thermal/thermal_zone0/temp) / 1000)) °C, load $(cut -d' ' -f1 /proc/loadavg)"
	sleep 5
done
echo "$B: at most $most MB (under 400 wanted). Was it playable?"; tail -8 /tmp/browser.log; grep -o "GET /frames-a-second-[0-9.]*" /tmp/browser-web.log | cut -d- -f4 | tr "\n" " "; echo
