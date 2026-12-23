#!/bin/bash
# fetch.sh <name>   Gets the pinned source of one emulator into /work/emu/<name>/source, without the files we may not
# pass on, and packs exactly that for publishing next to the program: /out/sources/<name>-<commit>.tar.xz
set -eo pipefail
D=/work/emu/$1/source
# the address book decides: a changed line means a new checkout
WANT=$(grep -hP "^$1\t" /src/emulators/{sources,apps,extras}.tsv) || { echo "no such emulator in sources.tsv, apps.tsv or extras.tsv: $1" >&2; exit 1; }
HERE=$(head -1 <<<"$WANT" | cut -f4)
[ "$(cat "$D.pin" 2>/dev/null)" = "$WANT" ] && [ -f "/out/sources/$1-${HERE:0:12}.tar.xz" ] && exit 0
rm -rf "$D" "$D.pin"; mkdir -p "$D" /out/sources
while IFS=$'\t' read -r name part url commit _ _ _ out; do
	P=$D/$part; mkdir -p "$P"
	git -C "$P" init -q
	git -C "$P" fetch -q --depth 1 "$url" "$commit"
	git -C "$P" -c advice.detachedHead=false checkout -q FETCH_HEAD
	[ "$(git -C "$P" rev-parse HEAD)" = "$commit" ] || { echo "$url is not at $commit" >&2; exit 1; }
	[ ! -f "$P/.gitmodules" ] || git -C "$P" submodule --quiet update --init --recursive --depth 1
	[ "$part" = "$(head -1 <<<"$WANT" | cut -f2)" ] && git -C "$P" show -s --format=%ct > "$D.date" && first=$commit
	[ "$out" = - ] || (cd "$P"; shopt -s globstar nullglob; IFS='|'; for f in $out; do rm -rf -- $f; done)
done <<<"$WANT"
find "$D" -name .git -prune -exec rm -rf {} +
rm -f /out/sources/"$1"-????????????.tar.xz	# exactly twelve: gpsp is not gpsp-standalone
tar -C "/work/emu/$1" --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$(cat "$D.date")" \
	--transform "s#^source#$1-${first:0:12}#" -cJf "/out/sources/$1-${first:0:12}.tar.xz" source
echo "$WANT" > "$D.pin"
