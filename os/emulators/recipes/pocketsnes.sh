REVISION=3
build() {
	# written for compilers that did not mind functions nobody had announced
	make CC="$T-gcc $CPU -std=gnu89 -fcommon -w" CXX="$T-g++ $CPU -fpermissive -w" STRIP=$T-strip SYSROOT= -j"${JOBS:-8}"
}
install_to() { alone PocketSNES; }
