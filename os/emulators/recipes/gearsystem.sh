REVISION=2
build() { make -C platforms/libretro $CROSS platform=classic_armv7_a7 GIT_VERSION=3.9.27; }
install_to() { core platforms/libretro/gearsystem_libretro.so; }
