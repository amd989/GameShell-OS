REVISION=1
# The GameShell's keypad: A = J, B = K, X = U, Y = I, START = Enter, SELECT = Space, MENU = Escape, L/R = H/L.
# Keys: A fire, B change fire, X/Y left/right sidekick.
build() {
	sed -i -e '/defaultKeySettings =/,/};/{s/SDL_SCANCODE_SPACE/SDL_SCANCODE_J/;s/SDL_SCANCODE_RETURN/SDL_SCANCODE_K/;s/SDL_SCANCODE_LCTRL/SDL_SCANCODE_U/;s/SDL_SCANCODE_LALT/SDL_SCANCODE_I/}' src/config.c
	grep -q SDL_SCANCODE_I, src/config.c || { echo "opentyrian: keys not set" >&2; return 1; }
	make $CROSS CC="$T-gcc $CPU" PKG_CONFIG=$T-pkg-config WITH_NETWORK=false
}
install_to() { alone opentyrian; }
