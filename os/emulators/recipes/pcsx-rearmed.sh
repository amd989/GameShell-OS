REVISION=1
# D.E.O.T.'s PCSX: the same source as Pcsx+, as a core for RetroArch.
build() { make -f Makefile.libretro $CROSS platform=classic_armv7_a7; }
install_to() { core pcsx_rearmed_libretro.so; }
