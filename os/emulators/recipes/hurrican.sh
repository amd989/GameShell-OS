REVISION=1
build() {
	cmake -S Hurrican -B out -G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=Release -DRENDERER=GLES2 \
		&& ninja -C out -j"${JOBS:-8}"
}
install_to() {
	alone out/hurrican
	mkdir -p "$P/usr/lib/gameshell/$NAME"; cp -r Hurrican/data Hurrican/lang "$P/usr/lib/gameshell/$NAME/"
	# data/textures/pvr holds PowerVR's texture tool (an x86-64 program, not ours to pass on) and its script: not needed to play
	rm -r "$P/usr/lib/gameshell/$NAME/data/textures/pvr"
}
