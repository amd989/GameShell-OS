#!/bin/sh
# Runs in the tools container (../build.sh). Makes gs-extra-<id>_*_all.deb of every extra in gsgames/extras.py that we do
# not build ourselves: a marker file, and what it needs from Debian. No other package of ours may name them: only the
# Extras page brings them.
set -e
. /src/versions.env
OUT=${GS_OUT:-/out/packages}
mkdir -p "$OUT"; rm -f "$OUT"/gs-extra-*_all.deb
PYTHONPATH=/src/games PYTHONDONTWRITEBYTECODE=1 python3 -c '
from gsgames.extras import EXTRAS
for x in EXTRAS:
    if not x.built:
        print(x.id, ", ".join(("gs-games", *x.depends)), x.label, sep="\t")' > /tmp/gs-extras
TAB=$(printf '\t')
while IFS="$TAB" read -r ID NEEDS LABEL; do
	P=/tmp/gs-extra-$ID
	rm -rf "$P"; mkdir -p "$P/DEBIAN" "$P/usr/share/gameshell/extras" "$P/usr/share/doc/gs-extra-$ID"
	: > "$P/usr/share/gameshell/extras/$ID"
	echo "GameShell OS, GPL-3.0. The programs it needs have their own licenses." > "$P/usr/share/doc/gs-extra-$ID/copyright"
	cat > "$P/DEBIAN/control" <<-C
		Package: gs-extra-$ID
		Version: $EXTRAS_VERSION
		Architecture: all
		Maintainer: GameShell OS
		Section: games
		Priority: optional
		Depends: $NEEDS
		Description: GameShell OS extra: $LABEL
		 Added and removed in Settings, Extras. D.E.O.T. V2 had it.
	C
	find "$P" -type d -exec chmod 755 {} +; find "$P" -type f -exec chmod 644 {} +
	dpkg-deb --root-owner-group -b "$P" "$OUT/gs-extra-${ID}_${EXTRAS_VERSION}_all.deb" >/dev/null
	echo "gs-extra-$ID $EXTRAS_VERSION"
done < /tmp/gs-extras
