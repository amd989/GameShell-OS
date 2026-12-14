#!/bin/bash
# test-games.sh   On the PC: fetches freely shared games for the systems the owner has none for, into os/out/test-games/.
# For trying the emulators on one's own device. They never go into the repository or the image. Robby Roto and Gridlee may
# only be downloaded from mamedev.org itself.
set -e
cd "$(dirname "$0")/../out"; mkdir -p test-games; cd test-games
get() {		# folder/name, address, sha256
	mkdir -p "$(dirname "$1")"
	[ -s "$1" ] || curl -fsSL -o "$1" "$2"
	echo "$3  $1" | sha256sum -c --quiet || { echo "not the expected file: $1 $(sha256sum < "$1")"; exit 1; }
}
GH=https://github.com RAW=https://raw.githubusercontent.com
B=https://buildbot.libretro.com/assets/cores
get MAME/robby.zip https://www.mamedev.org/roms/robby/robby.zip d3f7ae3afeeedb7d2476ea05e326a6a6f6e851c969f07a1de36133fcb4d0a8d8
get MAME/gridlee.zip https://www.mamedev.org/roms/gridlee/gridlee.zip df977ceba0ae1c8d0ecf489ae8423390ff5c7c76ce95f5ee6ba9bc892b18056e
get NESTOPIA/nova.nes $GH/NovaSquirrel/NovaTheSquirrel/releases/download/v1.0.6a/nova.nes e4780e90b9d1587489bfb797d2ca395be21371ea9262fa9f87f99324ec6960ab
get PicoDrive/firebrawl.bin $RAW/jerellsworth/FIREBRAWL/fb97490ad59ca4b7b3f3327468038c3e62c6e525/out/rom.bin 08e09ba381b11e4f7ac966c439394e0d994c9f958050244a491146d01679d216
get mupen64/kumi-daiko.n64 $GH/ptimonen/n64-riistahillo/releases/download/1.0/Kumi-Daiko-Beatoff-64.n64 52970a7a1cdfad5842e6cc5b845a863a4e5289a4fc106ba0ed8621eadb1ca1a3
get Fuse/nofuture.tap $RAW/EchoBeachUK/NoFuture/e07ad38b91661f97b2b2617480ae0c1d48df0a25/NoFuture.tap d625a5322151179ca8568d90b40b9fe1e26a938f45b7113f5736ada94b69e4c8
get archives/coleco.zip "$B/Coleco%20-%20Colecovision/Bruce%27s%20Controller%20Tester%20%28v1.0_2004%29.zip" 46c04e8d0d141599ad75cb44f6417d152de92c9b502545e9a4fd41e1f94d37f2
get archives/psx.zip "$B/Sony%20-%20PlayStation/240pTestSuitePS1-EMU.zip" 63f64dcd61bd35d277f9164d17563afc2de8e1adcd316a8e0a45ea753bfbf542
L=$RAW/mkukacka/lynx-spaceInvaders/701a2c38aea99ae2a406dda9988406f55642b8fe
for f in spaceInv.c sprites.c sprites.h consts.h; do mkdir -p archives/lynx; [ -s archives/lynx/$f ] || curl -fsSL -o archives/lynx/$f $L/$f; done
export MSYS_NO_PATHCONV=1
HERE=$(pwd -W 2>/dev/null || pwd)
docker run --rm --platform linux/amd64 -v "$HERE:/g" debian:trixie sh -c '
	apt-get update -qq; apt-get install -y -qq --no-install-recommends cc65 unzip zip >/dev/null 2>&1
	cd /g; mkdir -p COLECO PCSX LYNX GGEAR
	unzip -qo archives/psx.zip -d PCSX; unzip -qjo archives/coleco.zip -d COLECO
	# the same games packed, as many people keep them
	(cd NESTOPIA; zip -q nova-zipped.zip nova.nes); (cd PicoDrive; zip -q firebrawl-zipped.zip firebrawl.bin)
	(cd mupen64; zip -q kumi-zipped.zip kumi-daiko.n64)
	cp PicoDrive/firebrawl.bin GGEAR/firebrawl.md
	# written for an older cc65, which had other names for the buttons
	cd archives/lynx; { echo "#include <joystick.h>"; for n in UP DOWN LEFT RIGHT; do echo "#define JOY_BTN_$n(v) JOY_$n(v)"; done
	echo "#define JOY_BTN_FIRE(v) JOY_BTN_1(v)"; echo "#define JOY_BTN_FIRE2(v) JOY_BTN_2(v)";
 sed -e "/^extern char lynx/d" -e "s/&lynxtgi/tgi_static_stddrv/; s/&lynxjoy/joy_static_stddrv/" spaceInv.c; echo; echo "#include \"sprites.c\""; } > game.c
	cl65 -t lynx -O -o /g/LYNX/invaders.lnx game.c 2>&1 | grep -v Warning || [ -s /g/LYNX/invaders.lnx ]'
find . -path ./archives -prune -o -type f -print | sort
