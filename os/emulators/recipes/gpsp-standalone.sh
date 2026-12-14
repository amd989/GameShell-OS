REVISION=4
build() {
	# written for compilers that did not mind functions nobody had announced
	make -C raspberrypi $CROSS CC="$T-gcc $CPU -O3 -fgnu89-inline -std=gnu89 -fcommon -w -fpermissive"
}
install_to() {
	alone raspberrypi/gpsp
	install -D -m 644 -t "$P/usr/share/gameshell/gpsp" game_config.txt free-bios/bios/open_gba_bios.bin
}
