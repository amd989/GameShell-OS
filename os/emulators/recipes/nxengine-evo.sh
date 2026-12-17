REVISION=5
# PORTABLE: it looks for its own data next to the program, not in /usr/local/share; the player's files come first, from $XDG_DATA_HOME/nxengine/data
# The GameShell's keypad: A = J, B = K, X = U, Y = I, START = Enter, SELECT = Space, MENU = Escape, L/R = H/L.
# Keys: A jump, B fire, X/Y weapon back/on, SELECT inventory, L strafe, R map; Enter stays its menu key (one key, one action).
build() {
	sed -i -e 's/\[JUMPKEY\].key      = SDLK_z/[JUMPKEY].key      = SDLK_j/' -e 's/\[FIREKEY\].key      = SDLK_x/[FIREKEY].key      = SDLK_k/' \
		-e 's/\[STRAFEKEY\].key    = SDLK_c/[STRAFEKEY].key    = SDLK_h/' -e 's/\[PREVWPNKEY\].key   = SDLK_a/[PREVWPNKEY].key   = SDLK_u/' \
		-e 's/\[NEXTWPNKEY\].key   = SDLK_s/[NEXTWPNKEY].key   = SDLK_i/' -e 's/\[INVENTORYKEY\].key = SDLK_q/[INVENTORYKEY].key = SDLK_SPACE/' \
		-e 's/\[MAPSYSTEMKEY\].key = SDLK_w/[MAPSYSTEMKEY].key = SDLK_l/' src/input.cpp
	[ "$(grep -cE 'SDLK_(j|k|h|u|i|SPACE|l);' src/input.cpp)" -ge 7 ] || { echo "nxengine-evo: keys not set" >&2; return 1; }
	# Without saved settings it takes "640x480 Windowed": twice the screen, so the GameShell showed a quarter of the game.
	# gs-cavestory names the size for the screen it started on (1: 320x240, 9: 1280x720 on a TV); 320x240 otherwise.
	# Its saved settings hold a size too, written at every save: the screen it starts on decides over them, or one save on
	# a TV made it 1280x720 on the GameShell. A size chosen in its Options lasts until it ends.
	sed -i -e '1i #include <cstdlib>' -e 's|setfile->resolution     = 2; // 640x480 Windowed, should be safe value|setfile->resolution     = getenv("GS_NXENGINE_RESOLUTION") ? atoi(getenv("GS_NXENGINE_RESOLUTION")) : 1; // gs-cavestory|' \
		-e 's|input_set_mappings(settings->input_mappings);|input_set_mappings(settings->input_mappings); if (getenv("GS_NXENGINE_RESOLUTION")) settings->resolution = atoi(getenv("GS_NXENGINE_RESOLUTION")); // gs-cavestory|' src/settings.cpp
	[ "$(grep -c '// gs-cavestory' src/settings.cpp)" -eq 2 ] || { echo "nxengine-evo: resolution not set" >&2; return 1; }
	cmake -S . -B out -G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=Release -DPORTABLE=ON && ninja -C out -j"${JOBS:-8}"
}
install_to() {
	alone out/nxengine-evo
	[ ! -f out/nxextract ] || alone out/nxextract
	mkdir -p "$P/usr/lib/gameshell/$NAME/data"; cp -r data/. "$P/usr/lib/gameshell/$NAME/data/"	# the engine's own files, not the game's
}
