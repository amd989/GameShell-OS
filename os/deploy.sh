#!/bin/bash
# Sends the packages in out/packages to a GameShell over SSH and updates it: os/deploy.sh <address>
# The device must have this PC's public key (ssh-key.txt on its card).
set -e
[ -n "$1" ] || { echo "usage: $0 <address>" >&2; exit 2; }
HERE=$(dirname "$0")
"$HERE/build.sh" repo
tar -C "$HERE/out/repo" -cf - . | ssh "cpi@$1" '
	set -e
	D=/var/lib/gs-repo; K=/etc/apt/keyrings/gameshell-testing.asc
	sudo rm -rf $D.new; sudo mkdir -p $D.new /etc/apt/keyrings; sudo tar -C $D.new --no-same-owner -xf -
	[ -f $K ] || sudo install -m 644 $D.new/key.asc $K	# trusted once; from then on only this key counts
	sudo rm -rf $D; sudo mv $D.new $D
	printf "Types: deb\nURIs: file:%s\nSuites: testing\nComponents: main\nSigned-By: %s\n" $D $K | sudo tee /etc/apt/sources.list.d/gameshell.sources >/dev/null
	sudo rm -f /etc/apt/sources.list.d/gameshell-online.sources	# this PC only: the same versions from two places differ
	sudo gs-update install'
