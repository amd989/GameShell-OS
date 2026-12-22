#!/bin/sh
# check-public.sh   Reads tracked paths (git ls-files | sh check-public.sh) and refuses what must never be public:
# the owner's games and private keys, our scratch folders and build output. Exits 1 when anything is refused.
# (.md is left out of the game endings: it is every document here, and Mega Drive games also come as .gen and .smd.)
bad=0
while IFS= read -r f; do
	why=
	case "$f" in
		.superpowers/*|*/.superpowers/*) why="scratch, never public" ;;
		os/out/*) why="build output" ;;
		*.hcd) why="Bluetooth patch file, its license is not settled" ;;
		*.pub) ;;
		*.pem|*id_rsa*|*id_ed25519*|*secret*) why="a private key or secret" ;;
		os/tests/*|os/emulators/*) ;;
		*) case "$(printf '%s' "$f" | tr 'A-Z' 'a-z')" in
			*.gba|*.gb|*.gbc|*.nes|*.sfc|*.smc|*.gen|*.smd|*.32x|*.gg|*.col|*.lnx|*.n64|*.z64|*.v64|*.pbp|*.iso|*.cue|*.chd|*.bin|*.rom|*.p8|*.p8.png|*.tic)
				why="a game, never public" ;;
		   esac ;;
	esac
	[ -z "$why" ] || { echo "$f: $why"; bad=1; }
done
exit $bad
