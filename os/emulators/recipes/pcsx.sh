REVISION=4
build() {
	CROSS_COMPILE=$T- CFLAGS="$CPU" ASFLAGS="$CPU" SDL_CONFIG=/usr/bin/sdl-config \
		./configure --platform=generic --gpu=neon --sound-drivers=alsa --enable-neon --enable-threads
	make -j"${JOBS:-8}"
}
install_to() {
	alone pcsx
	cp -r frontend/320240/skin "$P/usr/lib/gameshell/pcsx/"		# its menu, drawn for a screen of 320x240
}
