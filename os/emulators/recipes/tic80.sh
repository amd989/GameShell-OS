REVISION=1
# SDL back end with Debian's SDL2 (it draws on KMS); sokol would need X11. Pro: as 0.5's tic80pro.
build() {
	cmake -S . -B out -G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=MinSizeRel \
		-DBUILD_SDL=On -DBUILD_SOKOL=Off -DBUILD_PRO=On -DBUILD_PLAYER=Off -DBUILD_LIBRETRO=Off -DBUILD_WITH_MRUBY=Off \
		-DPREFER_SYSTEM_SDL2=On -DUSE_GLES2=On && ninja -C out -j"${JOBS:-8}" tic80
}
install_to() { alone out/bin/tic80; }
