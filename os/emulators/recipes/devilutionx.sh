REVISION=1
# DevilutionX, built for game files unpacked by its own tool: so libmpq (GPL-2) is not inside the game, whose license
# limits who may sell it and the GPL allows no such limits. The tool is a program of its own and may use libmpq.
# cpigamesh is DevilutionX's own setting for the GameShell: the keypad's keys as a game pad, no network play.
# Every library it would download comes from our pinned parts (extras.tsv), so the published source is complete.
build() {
	local D=$PWD X="-G Ninja -DCMAKE_TOOLCHAIN_FILE=/src/emulators/armhf.cmake -DCMAKE_BUILD_TYPE=Release -DFETCHCONTENT_FULLY_DISCONNECTED=ON"
	cmake -S devilutionx -B out $X -DTARGET_PLATFORM=cpigamesh -DDISABLE_LTO=ON -DUNPACKED_MPQS=ON -DUNPACKED_SAVES=ON \
		-DBUILD_ASSETS_MPQ=OFF -DDEVILUTIONX_SYSTEM_LIBFMT=OFF -DDEVILUTIONX_SYSTEM_SDL_AUDIOLIB=OFF -DDEVILUTIONX_SYSTEM_SIMPLEINI=OFF \
		-DFETCHCONTENT_SOURCE_DIR_LIBFMT="$D/fmt" -DFETCHCONTENT_SOURCE_DIR_SDL_AUDIOLIB="$D/sdl-audiolib" \
		-DFETCHCONTENT_SOURCE_DIR_LIBSMACKERDEC="$D/libsmackerdec" -DFETCHCONTENT_SOURCE_DIR_SIMPLEINI="$D/simpleini" &&
		ninja -C out -j"${JOBS:-8}" || return 1
	! $T-nm out/devilutionx | grep -q libmpq || { echo "devilutionx: libmpq is in the game" >&2; return 1; }
	cmake -S mpq-tools -B tool $X -DFETCHCONTENT_SOURCE_DIR_DVL_GFX="$D/clx-conversion-tools" \
		-DFETCHCONTENT_SOURCE_DIR_LIBMPQ="$D/libmpq" -DFETCHCONTENT_SOURCE_DIR_ZLIB="$D/zlib" -DFETCHCONTENT_SOURCE_DIR_BZIP2="$D/bzip2" &&
		ninja -C tool -j"${JOBS:-8}" unpack_and_minify_mpq
}
install_to() {
	alone out/devilutionx
	alone tool/unpack_and_minify_mpq
	cp -r out/assets "$P/usr/lib/gameshell/$NAME/"	# DevilutionX's own pictures and texts, beside the program
	# Its entry of Home, and the picture beside it: DevilutionX's own for the GameShell, at Home's 80x80
	local M=$P/usr/share/gameshell/menu
	mkdir -p "$M"; echo devilutionx > "$M/34_DevilutionX.app"
	python3 -c 'import sys; from PIL import Image; Image.open(sys.argv[1]).convert("RGBA").resize((80, 80), Image.LANCZOS).save(sys.argv[2])' \
		devilutionx/Packaging/cpi-gamesh/Devilution.png "$M/DevilutionX.png"
}
