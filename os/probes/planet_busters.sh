#!/bin/sh
# planet_busters.sh <folder copied from a 0.5 card>   Does a program built for 0.5 still run? Run as root.
[ -x "$1/planet_busters" ] || chmod +x "$1/planet_busters" 2>/dev/null; [ -f "$1/planet_busters" ] || { sed -n 2p "$0"; exit 1; }
apt-get install -y -qq --no-install-recommends cage xwayland libsdl1.2debian libasound2-plugins >/dev/null
cp -r "$1" /tmp/pb; chmod +x /tmp/pb/planet_busters; chown -R cpi: /tmp/pb		# the games part cannot hold "executable"
echo "libraries it wants and does not find:"; ldd /tmp/pb/planet_busters | grep 'not found'
systemctl stop gs-test
systemd-run --wait --pipe --quiet -p User=cpi -p PAMName=login -p TTYPath=/dev/tty1 -p WorkingDirectory=/tmp/pb \
	-p "Environment=XDG_RUNTIME_DIR=/run/user/1000 SDL_AUDIODRIVER=alsa" cage -- ./planet_busters 2>&1 | tail -15
systemctl start gs-test
