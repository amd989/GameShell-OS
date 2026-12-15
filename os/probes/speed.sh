#!/bin/sh
# speed.sh   How fast games run in RetroArch, at the screen's rate and flat out. As root on the device, or on a 0.5 card as cpi.
# /tmp/speed.list: one game a line, "<emulator .so> <game>". Nothing is saved: own settings, saves go to /tmp.
# Two runs of different length each, so that the time to start cancels out. Warmest: the highest temperature meanwhile.
T=/tmp/speed; rm -rf $T; mkdir -p $T/saves
if [ -d /run/systemd/system ] && systemctl cat gs-launcher >/dev/null 2>&1; then NEW=1; else NEW=; export DISPLAY=:0; fi
{
	[ -z "$NEW" ] || cat <<C
video_driver = "gl"
video_context_driver = "kms"
video_fullscreen = "true"
video_vsync = "true"
video_smooth = "true"
audio_driver = "alsathread"
audio_device = "${AUDIO:-default}"
audio_latency = "${LATENCY:-64}"
audio_out_rate = "48000"
audio_resampler = "nearest"
input_driver = "null"
menu_driver = "rgui"
C
	cat <<C
config_save_on_exit = "false"
savefile_directory = "$T/saves"
savestate_directory = "$T/saves"
system_directory = "/data/bios"
savestate_auto_save = "false"
savestate_auto_load = "false"
history_list_enable = "false"
content_history_path = "$T/history.lpl"
pause_nonactive = "false"
C
} > $T/base.cfg
# The new system's screen always holds a picture until its next turn, so "flat out" needs a run that draws nothing there.
if [ "$NEW" ]; then
	sed 's/^video_driver.*/video_driver = "null"/; s/^video_vsync.*/video_vsync = "false"/' $T/base.cfg > $T/fast.cfg
	chown -R cpi: $T
	trap 'systemctl stop ra-speed 2>/dev/null; systemctl start gs-launcher' EXIT
	systemctl stop gs-launcher
else
	cp $T/base.cfg $T/fast.cfg; echo 'video_vsync = "false"' >> $T/fast.cfg
fi
echo 'audio_sync = "false"' >> $T/fast.cfg
temp() { cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo 0; }
now() { date +%s%N; }
run() {		# settings, frames, core, game -> "milliseconds code"
	a=$(now)
	if [ "$NEW" ]; then
		systemd-run --wait --unit=ra-speed --collect --quiet -p User=cpi -E PIPEWIRE_RUNTIME_DIR=/run/user/1000 -p TTYPath=/dev/tty1 -p RuntimeMaxSec=${MAX:-150} \
			-p StandardOutput=file:$T/last.txt -p StandardError=file:$T/last.txt \
			retroarch --verbose --config $T/$1.cfg --max-frames=$2 -L "$3" "$4"
	else
		timeout ${MAX:-150} retroarch --verbose --appendconfig $T/$1.cfg --max-frames=$2 -L "$3" "$4" >$T/last.txt 2>&1
	fi
	r=$?; echo $(( ($(now) - a) / 1000000 )) $r
	cat $T/last.txt >> $T/all.txt
}
fps() {		# settings, short, long, core, game
	: > $T/all.txt
	set -- "$@" $(run $1 $2 "$4" "$5") $(run $1 $3 "$4" "$5")
	echo "$1 $(awk "BEGIN{printf \"%.1f\", ($3-$2)*1000/($8-$6+0.0001)}") fps (${6}ms/$7 ${8}ms/$9), sound dropouts $(grep -ci underrun $T/all.txt)"
	grep '\[ERROR\]' $T/all.txt | grep -v MIDI | sort | uniq -c | head -5
}
while read -r core game; do
	[ -f "$core" ] && [ -f "$game" ] || { echo "missing: $core | $game"; continue; }
	echo "## $(basename "$core") | $(basename "$game")"
	( m=0; while :; do t=$(temp); [ $t -gt $m ] && m=$t && echo $m > $T/warmest; sleep 2; done ) & W=$!
	fps base 600 ${LONG:-2400} "$core" "$game"
	[ "$NORMAL" ] || fps fast 600 4800 "$core" "$game"
	kill $W; echo "warmest $(($(cat $T/warmest) / 1000)) °C"
done < ${1:-/tmp/speed.list}
echo done
