#!/bin/sh
# home_programs.sh [seconds]   Do the programs of Home start, draw, and leave /usr alone? Run as root; stops the launcher meanwhile.
# Each runs in cage as cpi with a fresh HOME, without its game files; a picture is taken after 6 s into /tmp/hp/<name>.png.
S=${1:-12}; D=/usr/lib/gameshell; W=/tmp/hp
rm -rf $W; mkdir -p $W; chown cpi: $W; touch $W/.start
trap 'systemctl stop hp-probe 2>/dev/null; systemctl start gs-launcher' EXIT
systemctl stop gs-launcher
for row in "nxengine-evo|$D/nxengine-evo|./nxengine-evo" "opentyrian|$D/opentyrian|./opentyrian" "tic80|$W|$D/tic80/tic80" \
	"commander|$W|$D/commander/commander" "hurrican|$W/home-hurrican|$D/hurrican/hurrican --pathdata $D/hurrican"; do
	n=${row%%|*}; r=${row#*|}; cwd=${r%%|*}; cmd=${r#*|}
	mkdir -p $W/home-$n; chown cpi: $W/home-$n
	systemd-run --unit=hp-probe --collect --quiet -p User=cpi -p PAMName=login -p TTYPath=/dev/tty1 -p WorkingDirectory=$cwd -p RuntimeMaxSec=$S \
		-p StandardOutput=file:$W/$n.log -p StandardError=file:$W/$n.log \
		-p "Environment=XDG_RUNTIME_DIR=/run/user/1000 HOME=$W/home-$n" cage -- $cmd
	i=0; while systemctl is-active -q hp-probe; do
		sleep 2; i=$((i + 2))
		[ $i = 6 ] && sudo -u cpi XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim $W/$n.png
	done
	echo "$n: ran about $i s (limit $S), picture: $(ls $W/$n.png 2>/dev/null || echo none), wrote in HOME: $(find $W/home-$n -type f | wc -l) files"
	grep -iE 'error|fail|not found|missing|cannot' $W/$n.log | grep -v EGL | tail -4 | sed 's/^/    /'
done
echo "written under /usr while they ran:"; find /usr -xdev -newer $W/.start -type f 2>/dev/null | head
