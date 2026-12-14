REVISION=1
build() { make $CROSS platform=classic_armv7_a7; }
install_to() { core handy_libretro.so; }
