REVISION=2
# The GameShell's keypad: A = J, B = K, X = U, Y = I, START = Enter, SELECT = Space, MENU = Escape, L/R = H/L.
# Its menus know only Enter (confirm) and Escape (back), in about sixty places; its own gamepad code maps confirm and
# back to those two as well. So the keypad's keys become those keys where it reads them: A = Enter, B = Escape,
# X = left Ctrl, Y = left Alt. Its keys for playing are in the first settings that gs-games copies into the player's
# home (A fire, SELECT change fire, X/Y left/right sidekick): once saved, they win over the defaults.
build() {
	sed -i 's/^void handleSdlEvents(void)$/static void gameshell_keys(SDL_Event *e)\n{\n\tif (e->type != SDL_KEYDOWN \&\& e->type != SDL_KEYUP)\n\t\treturn;\n\tconst SDL_Scancode s = e->key.keysym.scancode;\n\tconst SDL_Scancode t = s == SDL_SCANCODE_J ? SDL_SCANCODE_RETURN : s == SDL_SCANCODE_K ? SDL_SCANCODE_ESCAPE :\n\t\ts == SDL_SCANCODE_U ? SDL_SCANCODE_LCTRL : s == SDL_SCANCODE_I ? SDL_SCANCODE_LALT : s;\n\te->key.keysym.scancode = t;\n\te->key.keysym.sym = SDL_GetKeyFromScancode(t);\n}\n\nvoid handleSdlEvents(void)/' src/keyboard.c
	sed -i '/^\twhile (SDL_PollEvent(&ev))$/{n;s/^\t{$/\t{\n\t\tgameshell_keys(\&ev);/}' src/keyboard.c
	[ "$(grep -c 'gameshell_keys' src/keyboard.c)" = 2 ] || { echo "opentyrian: keypad keys not set" >&2; return 1; }
	make $CROSS CC="$T-gcc $CPU" PKG_CONFIG=$T-pkg-config WITH_NETWORK=false
}
install_to() { alone opentyrian; }
