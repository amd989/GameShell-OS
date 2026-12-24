#!/bin/bash
# Builds GameShell OS. Needs only Docker (Linux, or Windows with Git Bash).
#   os/build.sh test|kernel|uboot|sleep|emulators [name...]|packages|image|extras-check|repo|all
# Results: os/out/
set -e
cd "$(dirname "$0")"
mkdir -p out/packages
export MSYS_NO_PATHCONV=1               # Git Bash: leave container paths alone
HERE=$(pwd -W 2>/dev/null || pwd)
WORK=${GS_VOLUME:-gs-work}             # another name keeps a second build apart
docker volume create $WORK >/dev/null  # sources and build trees: the kernel needs a case-sensitive disk

tools() { docker build -q --platform linux/amd64 -t gs-os-tools tools >/dev/null; }
run() {	# run <extra docker options> -- <command...>
	local opts=()
	while [ "$1" != -- ]; do opts+=("$1"); shift; done; shift
	docker run --rm --platform linux/amd64 "${opts[@]}" -e JOBS="${JOBS:-8}" -e GS_BUILD -e GS_TWICE -e PYTHONDONTWRITEBYTECODE=1 \
		-v $WORK:/work -v "$HERE:/src:ro" -v "$HERE/../docs:/docs:ro" -v "$HERE/../LICENSES:/licenses:ro" -v "$HERE/../.github:/github:ro" -v "$HERE/out:/out" "${IMAGE:-gs-os-tools}" "$@"
}
cross() {	# the same with the emulators' compiler
	docker build -q --platform linux/amd64 -t gs-os-emulators emulators >/dev/null
	IMAGE=gs-os-emulators run -- "$@"
}
target() {
	case "$1" in
	test)     if [ $# -gt 1 ]; then run -- python3 -m pytest -q -p no:cacheprovider "${@:2}"; return; fi
	          run -- python3 -m pytest -q -p no:cacheprovider /src/tests --ignore /src/tests/test_emulators.py
	          target test-emulators ;;
	test-emulators) cross sh -c 'arm-linux-gnueabihf-gcc -o /tmp/load /src/emulators/load.c && python3 -m pytest -q -p no:cacheprovider /src/tests/test_emulators.py' ;;
	emulators) cross bash /src/emulators/build.sh "${@:2}" ;;
	kernel)   run -- sh /src/kernel/build.sh ;;
	uboot)    run -- sh /src/uboot/build.sh ;;
	sleep)    run -- sh /src/sleep/build.sh ;;
	packages) run -- sh -c 'sh /src/games/build.sh && sh /src/launcher/build.sh && sh /src/base/build.sh && sh /src/apps/build.sh && sh /src/extras/build.sh && sh /src/release/package.sh' ;;
	image)    run --privileged -- sh /src/image/build.sh ;;
	extras-check) run --privileged -- sh /src/extras/check.sh ;;
	repo)     run -- sh /src/repo.sh ;;
	sources)  run -- sh /src/release/sources.sh ;;
	all)      for t in kernel uboot sleep emulators packages image; do target $t; done ;;
	*) echo "usage: $0 test|kernel|uboot|sleep|emulators|packages|image|extras-check|repo|all" >&2; exit 2 ;;
	esac
}
tools
target "${1:-all}" "${@:2}"
