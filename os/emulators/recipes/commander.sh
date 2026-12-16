REVISION=2
# Its font Fiery_Turk.ttf has no license and is left out of the source; FreeSans, which it also has, is used instead.
# The GameShell's keypad: A = J, B = K, X = U, Y = I, START = Enter, SELECT = Space, MENU = Escape, L/R = H/L.
# Keys: A open, B up a folder, X select, Y operations, START copy to the other side, MENU its own menu, L/R a page.
build() {
	# image_viewer.cpp names the wrong class for gamepadHold at this commit; SDL2 builds need ImageViewer's
	sed -i 's/^bool CCommander::gamepadHold/bool ImageViewer::gamepadHold/' image_viewer.cpp
	# Each window has its own loop, and the end (SIGTERM when MENU is held) closed only the one on top: with its menu
	# open it went on, and the launcher had to kill it. Passed on, the windows below end too.
	sed -i 's/case SDL_QUIT: return m_retVal;/case SDL_QUIT: SDL_PushEvent(\&event); return m_retVal;/' window.cpp
	grep -q 'case SDL_QUIT: SDL_PushEvent(&event);' window.cpp || { echo "commander: the end is not passed on" >&2; return 1; }
	# Its panes default to getenv("PWD") and getenv("HOME"); nothing sets PWD when the launcher starts it, and a null
	# string ends it at once. Left: the GAMES drive, right: cpi's home (a missing folder falls back to /).
	# Disk information runs df on FILE_SYSTEM: the folder, as the card's device is mmcblk0 or mmcblk1.
	cmake -S . -B out -G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=Release -DTARGET_PLATFORM=host \
		-DUSE_SDL2=ON -DWITH_SYSTEM_SDL_TTF=ON -DWITH_SYSTEM_SDL_GFX=ON -DASAN=OFF -DUBSAN=OFF \
		-DRES_DIR='"/usr/lib/gameshell/commander/res/"' -DFILE_SYSTEM='"/data"' \
		-DPATH_DEFAULT='"/data"' -DPATH_DEFAULT_RIGHT='"/home/cpi"' \
		-DCMDR_KEY_OPEN=SDLK_j -DCMDR_KEY_PARENT=SDLK_k -DCMDR_KEY_SELECT=SDLK_u -DCMDR_KEY_OPERATION=SDLK_i \
		-DCMDR_KEY_TRANSFER=SDLK_RETURN -DCMDR_KEY_PAGEUP=SDLK_h -DCMDR_KEY_PAGEDOWN=SDLK_l && ninja -C out -j"${JOBS:-8}"
}
install_to() {
	alone out/commander
	mkdir -p "$P/usr/lib/gameshell/$NAME/res"; cp -r res/. "$P/usr/lib/gameshell/$NAME/res/"
}
