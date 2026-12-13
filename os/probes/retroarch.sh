#!/bin/sh
# retroarch.sh [a game for Game Boy]   Run as root, only after heat.py has printed PASS.
# Debian's RetroArch straight on the screen: five minutes of a game, with its frame rate and the temperature.
apt-get install -y -qq --no-install-recommends retroarch libretro-gambatte >/dev/null || exit 1
G=${1:-/data/games/MGBA/2048.gb}; [ -f "$G" ] || { echo "no game at $G"; exit 1; }
D=/home/cpi/.config/retroarch-probe; mkdir -p $D
cat > $D/probe.cfg <<C
video_driver = "gl"
video_context_driver = "kms"
video_fullscreen = "true"
video_vsync = "true"
audio_driver = "alsathread"
audio_device = "plughw:0"
input_driver = "udev"
fps_show = "true"
config_save_on_exit = "false"
input_player1_a = "j"
input_player1_b = "k"
input_player1_x = "u"
input_player1_y = "i"
input_player1_l = "h"
input_player1_r = "l"
input_player1_l2 = "y"
input_player1_r2 = "o"
input_player1_start = "enter"
input_player1_select = "space"
input_exit_emulator = "escape"
input_menu_toggle = "backspace"
C
# The keypad types letters, and RetroArch has shortcuts on them: k (B) pauses, h restarts the game, l runs it fast.
for k in frame_advance reset hold_fast_forward toggle_fast_forward movie_record_toggle netplay_flip_players cheat_toggle cheat_index_plus; do
	echo "input_$k = \"nul\"" >> $D/probe.cfg
done
chown -R cpi: $D; retroarch --features 2>/dev/null | grep -iE 'KMS|EGL|GLES|ALSA|udev' | head
systemctl stop gs-test
systemd-run --unit=ra-probe --quiet -p User=cpi -p PAMName=login -p TTYPath=/dev/tty1 -p StandardOutput=file:/tmp/ra.log -p StandardError=file:/tmp/ra.log \
	retroarch --verbose --config $D/probe.cfg --max-frames=18000 -L /usr/lib/arm-linux-gnueabihf/libretro/gambatte_libretro.so "$G"
t0=$(date +%s); max=0
while systemctl is-active -q ra-probe; do
	t=$(($(cat /sys/class/thermal/thermal_zone0/temp) / 1000)); [ $t -gt $max ] && max=$t; sleep 5
	[ $(($(date +%s) - t0)) -gt 400 ] && systemctl stop ra-probe
done
s=$(($(date +%s) - t0)); systemctl start gs-test
echo "18000 frames in $s s: $((18000 / s)) frames a second (59 or more is full speed). Warmest: $max °C"
grep -iE 'error|failed|kms|GL_RENDERER|\[ALSA\]|underrun' /tmp/ra.log | head -20
