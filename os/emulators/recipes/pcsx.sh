REVISION=2
build() {
	CROSS_COMPILE=$T- CFLAGS="$CPU" ASFLAGS="$CPU" SDL_CONFIG=/usr/bin/sdl-config \
		./configure --platform=generic --gpu=neon --sound-drivers=alsa --enable-neon --enable-threads
	make -j"${JOBS:-8}"
}
install_to() { alone pcsx; }
