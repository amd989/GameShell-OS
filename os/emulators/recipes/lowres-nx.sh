REVISION=1
# Its makefile names the PC's compiler. -mapping 1 is its own table for the GameShell's keypad; -zoom 1 shows the whole
# picture at 300x240 (D.E.O.T.'s -zoom 3 pulled it out of shape). Its example games are left out: they belong to others.
build() {
	local I=
	for d in core core/{machine,accessories,datamanager,interpreter,libraries,overlay}; do I="$I -I $d"; done
	$T-gcc $CPU -O2 -w -D__LINUX__ $I -o LowResNX core/*.c core/*/*.c sdl/*.c $($PKG_CONFIG --cflags --libs sdl2) -lm
}
install_to() {
	alone LowResNX
	local M=$P/usr/share/gameshell/menu/52_LowResNX
	mkdir -p "$M"
	cat > "$M/action.config" <<-A
		ROM=/home/cpi/games/LowResNX
		EXT=nx
		LAUNCHER=/usr/lib/gameshell/lowres-nx/LowResNX -disabledev yes -fullscreen yes -zoom 1 -mapping 1 -disabledelay yes
		TITLE=LowRes NX Games
	A
}
