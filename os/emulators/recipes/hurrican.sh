REVISION=2
# The GameShell's keypad: A = J, B = K, X = U, Y = I, START = Enter, SELECT = Space, MENU = Escape, L/R = H/L.
# Keys: A jump, B shoot, X lightning, Y grenade, SELECT power line (its own), START weapon (its own), L smart bomb.
build() {
	f=Hurrican/src/Gameplay.cpp
	sed -i -e 's/Player\[0\].AktionKeyboard\[AKTION_JUMP\] = DIK_LALT/Player[0].AktionKeyboard[AKTION_JUMP] = DIK_J/' \
		-e 's/Player\[0\].AktionKeyboard\[AKTION_SHOOT\] = DIK_LCONTROL/Player[0].AktionKeyboard[AKTION_SHOOT] = DIK_K/' \
		-e 's/Player\[0\].AktionKeyboard\[AKTION_BLITZ\] = DIK_LSHIFT/Player[0].AktionKeyboard[AKTION_BLITZ] = DIK_U/' \
		-e 's/Player\[0\].AktionKeyboard\[AKTION_GRANATE\] = DIK_RCONTROL/Player[0].AktionKeyboard[AKTION_GRANATE] = DIK_I/' \
		-e 's/Player\[0\].AktionKeyboard\[AKTION_SMARTBOMB\] = DIK_RSHIFT/Player[0].AktionKeyboard[AKTION_SMARTBOMB] = DIK_H/' $f
	grep -q 'AKTION_SMARTBOMB\] = DIK_H' $f || { echo "hurrican: keys not set" >&2; return 1; }
	cmake -S Hurrican -B out -G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=Release -DRENDERER=GLES2 \
		&& ninja -C out -j"${JOBS:-8}"
}
install_to() {
	alone out/hurrican
	mkdir -p "$P/usr/lib/gameshell/$NAME"; cp -r Hurrican/data Hurrican/lang "$P/usr/lib/gameshell/$NAME/"
	# data/textures/pvr holds PowerVR's texture tool (an x86-64 program, not ours to pass on) and its script: not needed to play
	rm -r "$P/usr/lib/gameshell/$NAME/data/textures/pvr"
}
