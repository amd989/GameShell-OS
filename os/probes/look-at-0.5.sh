#!/bin/sh
# look-at-0.5.sh   On a ClockworkOS 0.5 card, as cpi, over SSH. Reads only: how its standalone emulators are set up, which
# BIOS files it has (names and checksums, not the files), where saves lie. Prints everything; writes nothing but /tmp.
s() { echo; echo "===== $*"; }
cd ~
s bios; find ~/apps/emulators/bios ~/.config/retroarch/system ~/apps/emulators -maxdepth 3 -type f \( -iname '*.bin' -o -iname '*.rom' -o -iname 'kick*' -o -iname '*.img' \) -exec md5sum {} + 2>/dev/null
s emulators; ls -la ~/apps/emulators
s saves; find ~ /usr/local -type f \( -name '*.srm' -o -name '*.sav' -o -name '*.eep' -o -name '*.sra' -o -name '*.fla' -o -name '*.mpk' -o -name '*.mcd' -o -name '*.mcr' -o -name '*.nv' -o -name '*.hi' -o -name '*.state*' -o -name '*.rtc' \) 2>/dev/null | head -60
for f in ~/.config/mupen64plus/*.cfg /usr/local/share/mupen64plus/InputAutoCfg.ini ~/.pcsx/pcsx.cfg ~/apps/emulators/.pcsx/pcsx.cfg ~/apps/emulators/conf/*.conf ~/apps/emulators/conf/*.uae ~/.uae4arm/* ~/conf/* ; do
	[ -f "$f" ] && { s "$f"; head -c 20000 "$f" | strings; }
done
s layout; cat ~/launcher/sys.py/.buttonslayout ~/launcher/.buttonslayout 2>/dev/null
s hidden folders; ls -la ~ ~/.snes96_snapshots 2>/dev/null
