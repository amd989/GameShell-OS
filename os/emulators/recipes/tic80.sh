REVISION=1
# SDL back end with Debian's SDL2 (it draws on KMS); sokol would need X11. Pro: as 0.5's tic80pro.
# The GameShell's keypad: A = J, B = K, X = U, Y = I, START = Enter, SELECT = Space, MENU = Escape, L/R = H/L.
# Keys: TIC-80's A B X Y are the keypad's (its own were Z X A S).
build() {
	sed -i '/static const SDL_Scancode Scancodes\[\] =/,/};/{s/SDL_SCANCODE_Z,/SDL_SCANCODE_J,/;s/SDL_SCANCODE_X,/SDL_SCANCODE_K,/;s/SDL_SCANCODE_A,/SDL_SCANCODE_U,/;s/SDL_SCANCODE_S,/SDL_SCANCODE_I,/}' src/system/sdl/main.c
	grep -q 'SDL_SCANCODE_I,' src/system/sdl/main.c || { echo "tic80: keys not set" >&2; return 1; }
	cmake -S . -B out -G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=MinSizeRel \
		-DBUILD_SDL=On -DBUILD_SOKOL=Off -DBUILD_PRO=On -DBUILD_PLAYER=Off -DBUILD_LIBRETRO=Off -DBUILD_WITH_MRUBY=Off \
		-DPREFER_SYSTEM_SDL2=On -DUSE_GLES2=On && ninja -C out -j"${JOBS:-8}" tic80
}
install_to() { alone out/bin/tic80; }
