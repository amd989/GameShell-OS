REVISION=1
build() { make $CROSS platform=classic_armv7_a7 USE_BLARGG_APU=1; }
install_to() { core snes9x2005_plus_libretro.so; }
