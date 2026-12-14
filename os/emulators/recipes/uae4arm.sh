REVISION=2
build() { make PLATFORM=arm32-neon-sdl CC="$T-gcc $CPU" CXX="$T-g++ $CPU" STRIP=$T-strip SDL_CFLAGS="$($T-pkg-config --cflags sdl12_compat)" XML2_CFLAGS="$($T-pkg-config --cflags libxml-2.0)" -j"${JOBS:-8}" CAPS= uae4arm; }
install_to() {
	alone uae4arm
	mkdir -p "$P/usr/share/gameshell/uae4arm"; cp -r data "$P/usr/share/gameshell/uae4arm/"
}
