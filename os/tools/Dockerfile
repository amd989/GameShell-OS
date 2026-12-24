# Everything needed to build and test, so a build needs only Docker.
FROM debian:trixie
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
	gcc libc6-dev gcc-arm-linux-gnueabihf libc6-dev-armhf-cross gcc-or1k-elf binutils-or1k-elf make bc bison flex libssl-dev libelf-dev libgnutls28-dev uuid-dev libsdl2-dev \
	xz-utils cpio kmod patch perl curl ca-certificates swig rsync git \
	python3 python3-dev python3-setuptools python3-pyelftools python3-pytest python3-gi gir1.2-glib-2.0 \
	device-tree-compiler u-boot-tools fdisk dosfstools mtools exfatprogs e2fsprogs \
	retroarch libretro-core-info libarchive-tools \
	glslang-tools python3-pygame python3-dbus-fast python3-dbusmock python3-yaml dbus fonts-noto-cjk ttf-bitstream-vera \
	apt-utils gnupg mmdebstrap qemu-user-binfmt arch-test debian-archive-keyring \
	&& rm -rf /var/lib/apt/lists/*
