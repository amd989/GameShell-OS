REVISION=1
build() { make -f Makefile.libretro $CROSS platform=classic_armv7_a7; }
install_to() { core fuse_libretro.so; }
