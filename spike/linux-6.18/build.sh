#!/bin/bash
# Throwaway GameShell test image: Linux 6.18 on the GameShell's own screen.
#   ./build.sh            everything
#   ./build.sh kernel|uboot|image
# Needs only Docker (Linux, macOS, or Windows with Git Bash). Output: out/
set -e
cd "$(dirname "$0")"
mkdir -p out
export MSYS_NO_PATHCONV=1   # Git Bash: leave container paths alone
HERE=$(pwd -W 2>/dev/null || pwd)
docker volume create gs-work >/dev/null   # sources: the kernel needs a case-sensitive disk
run() {
	docker run --rm --platform linux/amd64 $2 -e JOBS="${JOBS:-8}" \
		-v gs-work:/work -v "$HERE:/src:ro" -v "$HERE/out:/out" debian:trixie sh "/src/$1"
}
case "${1:-all}" in
kernel) run kernel/build.sh ;;
uboot)  run uboot/build.sh ;;
image)  run rootfs/build.sh --privileged ;;
all)    run kernel/build.sh; run uboot/build.sh; run rootfs/build.sh --privileged ;;
*) echo "usage: $0 [kernel|uboot|image|all]" >&2; exit 2 ;;
esac
