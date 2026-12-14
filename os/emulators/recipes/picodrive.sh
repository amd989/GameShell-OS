REVISION=1
build() {
	# its Mega Drive processor in ARM assembly is written by a program that has to run here, not on the GameShell
	make -C cpu/cyclone CONFIG_FILE=../cyclone_config.h HAVE_ARMv6=1
	make -f Makefile.libretro $CROSS platform=classic_armv7_a7 GIT_REVISION=
}
install_to() { core picodrive_libretro.so; }
