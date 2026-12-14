REVISION=1
build() { make -f Makefile.libretro $CROSS platform=classic_armv7_a7; }
install_to() {
	core bluemsx_libretro.so
	# what it needs to know about a ColecoVision; the console's own ROM has to come from the player
	local D=$P/usr/share/gameshell/bluemsx
	mkdir -p "$D/Machines"; cp -r system/bluemsx/Databases "$D/"; cp -r "system/bluemsx/Machines/COL - ColecoVision" "$D/Machines/"
}
