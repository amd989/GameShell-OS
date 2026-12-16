REVISION=1
# PORTABLE: it looks for its own data next to the program, not in /usr/local/share; the player's files come first, from $XDG_DATA_HOME/nxengine/data
build() {
	cmake -S . -B out -G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=Release -DPORTABLE=ON && ninja -C out -j"${JOBS:-8}"
}
install_to() {
	alone out/nxengine-evo
	[ ! -f out/nxextract ] || alone out/nxextract
	mkdir -p "$P/usr/lib/gameshell/$NAME/data"; cp -r data/. "$P/usr/lib/gameshell/$NAME/data/"	# the engine's own files, not the game's
}
