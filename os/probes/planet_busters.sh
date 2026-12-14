#!/bin/sh
# planet_busters.sh <folder copied from a 0.5 card> [seconds]   Does a program built for 0.5 still run? Run as root.
F=$1; S=${2:-120}; [ -f "$F/planet_busters" ] || { sed -n 2p "$0"; exit 1; }
apt-get install -y -qq --no-install-recommends cage xwayland grim libsdl1.2debian libasound2-plugins >/dev/null || exit 1
rm -rf /tmp/pb /tmp/pb.log /tmp/pb.png; cp -r "$F" /tmp/pb; chmod +x /tmp/pb/planet_busters; chown -R cpi: /tmp/pb	# the games part cannot hold "executable"
echo "libraries it wants and does not find:"; ldd /tmp/pb/planet_busters | grep 'not found'
trap 'systemctl stop pb-probe 2>/dev/null; systemctl start gs-test' EXIT
systemctl stop gs-test
# It brings its own old libraries. One (libmad) asks for a stack that may run code, which today's glibc refuses: execstack=2
# allows it for this program alone. Its old ALSA cannot load today's plugins, so it gets the sound chip by name.
systemd-run --unit=pb-probe --collect --quiet -p User=cpi -p PAMName=login -p TTYPath=/dev/tty1 -p WorkingDirectory=/tmp/pb -p RuntimeMaxSec=$S \
	-p StandardOutput=file:/tmp/pb.log -p StandardError=file:/tmp/pb.log \
	-p "Environment=XDG_RUNTIME_DIR=/run/user/1000 SDL_AUDIODRIVER=alsa AUDIODEV=plughw:0 GLIBC_TUNABLES=glibc.rtld.execstack=2" \
	cage -- ./planet_busters
i=0; while systemctl is-active -q pb-probe; do
	sleep 5; i=$((i + 5))
	[ $i = 15 ] && sudo -u cpi XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim /tmp/pb.png
done
echo "ran for about $i s (limit $S), picture after 15 s: $(ls /tmp/pb.png 2>/dev/null || echo none)"; grep -E 'rror' /tmp/pb.log | grep -v EGL | tail
