REVISION=1
# Its font Fiery_Turk.ttf has no license and is left out of the source; FreeSans, which it also has, is used instead.
build() {
	# image_viewer.cpp names the wrong class for gamepadHold at this commit; SDL2 builds need ImageViewer's
	sed -i 's/^bool CCommander::gamepadHold/bool ImageViewer::gamepadHold/' image_viewer.cpp
	# Its panes default to getenv("PWD") and getenv("HOME"); nothing sets PWD when the launcher starts it, and a null
	# string ends it at once. Left: the GAMES drive, right: cpi's home (a missing folder falls back to /).
	cmake -S . -B out -G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=Release -DTARGET_PLATFORM=host \
		-DUSE_SDL2=ON -DWITH_SYSTEM_SDL_TTF=ON -DWITH_SYSTEM_SDL_GFX=ON -DASAN=OFF -DUBSAN=OFF \
		-DRES_DIR='"/usr/lib/gameshell/commander/res/"' -DFILE_SYSTEM='"/dev/mmcblk0p3"' \
		-DPATH_DEFAULT='"/data"' -DPATH_DEFAULT_RIGHT='"/home/cpi"' && ninja -C out -j"${JOBS:-8}"
}
install_to() {
	alone out/commander
	mkdir -p "$P/usr/lib/gameshell/$NAME/res"; cp -r res/. "$P/usr/lib/gameshell/$NAME/res/"
}
