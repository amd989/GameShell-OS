#!/bin/sh
# bluetooth.sh scan | pair <address> | play <address> pipewire|bluealsa      Run as root.
case $1 in
scan) bluetoothctl power on; bluetoothctl --timeout 20 scan on >/dev/null; bluetoothctl devices ;;
pair) bluetoothctl power on; bluetoothctl --timeout 15 scan on >/dev/null; bluetoothctl --agent NoInputNoOutput pair "$2"; bluetoothctl trust "$2"; bluetoothctl connect "$2" ;;
play)
	python3 - <<'P'
import math, struct, wave
# slow sweeps, so a gap is easy to hear; six seconds that end as they began, 50 times: five minutes without a seam
ph, part = 0, bytearray()
for n in range(44100 * 6):
    part += struct.pack("<hh", *[int(6000 * math.sin(ph))] * 2)
    ph += 2 * math.pi * (330 + 110 * math.sin(2 * math.pi * n / 44100 / 6)) / 44100
with wave.open("/tmp/music.wav", "wb") as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(44100)
    w.writeframes(bytes(part) * 50)
P
	cpu() { awk '/^cpu /{print $2+$3+$4+$6+$7+$8, $2+$3+$4+$5+$6+$7+$8}' /proc/stat; }
	set -- "$1" "$2" "${3:-bluealsa}" $(cpu)
	if [ "$3" = bluealsa ]; then
		apt-get install -y -qq bluez-alsa-utils >/dev/null; systemctl start bluealsa; sleep 2; bluetoothctl connect "$2"; sleep 3
		aplay -D "bluealsa:DEV=$2" /tmp/music.wav 2>&1
	else
		apt-get install -y -qq pipewire wireplumber pipewire-alsa libspa-0.2-bluetooth pipewire-bin >/dev/null; systemctl stop bluealsa 2>/dev/null
		# without this, Bluetooth is only for someone logged in at the device itself, not for a service or SSH
		C=/home/cpi/.config/wireplumber/wireplumber.conf.d; sudo -u cpi mkdir -p $C
		echo 'wireplumber.profiles = { main = { monitor.bluez.seat-monitoring = disabled } }' > $C/bluetooth.conf
		loginctl enable-linger cpi; R="sudo -u cpi XDG_RUNTIME_DIR=/run/user/1000"; $R systemctl --user restart pipewire wireplumber; sleep 3; bluetoothctl connect "$2"; sleep 5
		$R pw-play /tmp/music.wav
	fi
	set -- "$@" $(cpu); echo "$3: CPU $(( ($6 - $4) * 100 / ($7 - $5) )) % of all four cores while playing" ;;
*) sed -n 2p "$0" ;;
esac
