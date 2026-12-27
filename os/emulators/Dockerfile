# Builds the emulators for the GameShell's processor on an ordinary PC: a cross compiler and Debian's ARM libraries.
FROM debian:trixie
RUN dpkg --add-architecture armhf && apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
	crossbuild-essential-armhf gcc g++ dpkg-dev make git ca-certificates pkg-config pkgconf patch perl python3 python3-pytest file xz-utils bc qemu-user python3-pil \
	zlib1g-dev:armhf libpng-dev:armhf libasound2-dev:armhf libsdl2-dev:armhf libsdl1.2-dev:armhf libsdl-image1.2-dev:armhf \
	libsdl-ttf2.0-dev:armhf libsdl-gfx1.2-dev:armhf libguichan-dev:armhf libxml2-dev:armhf libflac-dev:armhf libmpg123-dev:armhf libmpeg2-4-dev:armhf \
	libgles-dev:armhf libegl-dev:armhf libfreetype-dev:armhf \
	cmake ninja-build libsdl2-mixer-dev:armhf libsdl2-image-dev:armhf libsdl2-ttf-dev:armhf libsdl2-gfx-dev:armhf libjpeg-dev:armhf libepoxy-dev:armhf \
	&& rm -rf /var/lib/apt/lists/*
