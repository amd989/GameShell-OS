#!/bin/sh
# browser.sh [cog|chromium]   One of GSPLauncher's games (github.com/pleft/GSP, MIT) without a desktop. Run as root.
B=${1:-cog}
apt-get install -y -qq --no-install-recommends git cage $B >/dev/null || exit 1
[ -d /tmp/GSP ] || git clone -q --depth 1 https://github.com/pleft/GSP /tmp/GSP || exit 1
chmod -R a+rX /tmp/GSP; cd /tmp/GSP; python3 -m http.server 8033 --bind 127.0.0.1 >/dev/null 2>&1 & W=$!
U=http://127.0.0.1:8033/GSPGames/breakout/
systemctl stop gs-test
if [ $B = cog ]; then set -- cog --platform=drm "$U"; else set -- cage -- chromium --kiosk --ozone-platform=wayland --no-first-run "$U"; fi
systemd-run --unit=browser-probe --quiet -p User=cpi -p PAMName=login -p TTYPath=/dev/tty1 -p RuntimeMaxSec=120 \
	-p "Environment=XDG_RUNTIME_DIR=/run/user/1000" -p StandardOutput=file:/tmp/browser.log -p StandardError=file:/tmp/browser.log "$@"
most=0; while systemctl is-active -q browser-probe; do
	m=$(($(systemctl show -P MemoryCurrent browser-probe 2>/dev/null || echo 0) / 1048576)); [ $m -gt $most ] && most=$m; sleep 3
done
kill $W; systemctl start gs-test
echo "$B: at most $most MB (under 400 wanted). Was it playable?"; tail -8 /tmp/browser.log
