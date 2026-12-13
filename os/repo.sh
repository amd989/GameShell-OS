#!/bin/sh
# Makes a signed apt repository: repo.sh [packages folder] [repository folder]. Runs in the tools container.
# The key is a throwaway one for testing, kept in the gs-work volume. Releases use the owner's own key (stage 5).
set -e
IN=${1:-/out/packages} R=${2:-/out/repo} SUITE=testing
export GNUPGHOME=${GS_KEYS:-/work/os/testkey}
if [ ! -d "$GNUPGHOME" ]; then
	mkdir -m 700 "$GNUPGHOME"
	printf '%%no-protection\nKey-Type: eddsa\nKey-Curve: ed25519\nName-Real: GameShell OS TEST key\nExpire-Date: 0\n%%commit\n' | gpg --batch -q --gen-key 2>/dev/null
fi
rm -rf "$R"; mkdir -p "$R/pool" "$R/dists/$SUITE/main/binary-armhf"
cp "$IN"/*.deb "$R/pool/"
cd "$R"
apt-ftparchive packages pool > dists/$SUITE/main/binary-armhf/Packages
# (the tests run on this machine's own architecture; our "all" packages are the same there)
for a in all amd64; do mkdir -p dists/$SUITE/main/binary-$a; cp dists/$SUITE/main/binary-armhf/Packages dists/$SUITE/main/binary-$a/; done
apt-ftparchive -o APT::FTPArchive::Release::Origin=GameShell -o APT::FTPArchive::Release::Suite=$SUITE \
	-o APT::FTPArchive::Release::Codename=$SUITE -o APT::FTPArchive::Release::Architectures="armhf amd64 all" \
	-o APT::FTPArchive::Release::Components=main release dists/$SUITE > Release
mv Release dists/$SUITE/Release
gpg --batch -q --yes --clearsign -o dists/$SUITE/InRelease dists/$SUITE/Release
gpg --batch -q --export --armor > key.asc
chmod -R a+rX .
