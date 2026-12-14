REVISION=3
build() {
	local p O="CROSS_COMPILE=$T- HOST_CPU=armv7 NEON=1 USE_GLES=1 VULKAN=0 OSD=0 PIE=1 V=1 OPTFLAGS=-O3 SHAREDIR=/usr/share/gameshell/mupen64plus COREDIR=/usr/lib/gameshell/mupen64plus PLUGINDIR=/usr/lib/gameshell/mupen64plus APIDIR=$PWD/core/src/api"
	for p in core ui-console video-rice rsp-hle audio-sdl input-sdl; do
		make -C "$p/projects/unix" $O CC="$T-gcc $CPU" CXX="$T-g++ $CPU" SDL_CFLAGS="$($T-pkg-config --cflags sdl2)" SDL_LDLIBS="$($T-pkg-config --libs sdl2)" -j"${JOBS:-8}" all || return 1
	done
}
install_to() {
	local f
	alone ui-console/projects/unix/mupen64plus
	for f in core/projects/unix/libmupen64plus.so.2 {video-rice,rsp-hle,audio-sdl,input-sdl}/projects/unix/mupen64plus-*.so; do
		install -D -m 644 "$(readlink -f "$f")" "$P/usr/lib/gameshell/mupen64plus/$(basename "$f")"
	done
	install -D -m 644 -t "$P/usr/share/gameshell/mupen64plus" core/data/mupen64plus.ini core/data/font.ttf video-rice/data/RiceVideoLinux.ini input-sdl/data/InputAutoCfg.ini
}
