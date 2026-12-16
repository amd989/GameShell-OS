REVISION=1
build() { make $CROSS platform=unix CC="$T-gcc $CPU" CXX="$T-g++ $CPU"; }
install_to() { core chailove_libretro.so; }
