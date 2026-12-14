#!/bin/bash
# Builds GameShell OS. Needs only Docker (Linux, or Windows with Git Bash).
#   os/build.sh test|kernel|uboot|packages|image|repo|all
# Results: os/out/
set -e
cd "$(dirname "$0")"
mkdir -p out/packages
export MSYS_NO_PATHCONV=1               # Git Bash: leave container paths alone
HERE=$(pwd -W 2>/dev/null || pwd)
docker volume create gs-work >/dev/null # sources and build trees: the kernel needs a case-sensitive disk

tools() { docker build -q --platform linux/amd64 -t gs-os-tools tools >/dev/null; }
run() {	# run <extra docker options> -- <command...>
	local opts=()
	while [ "$1" != -- ]; do opts+=("$1"); shift; done; shift
	docker run --rm --platform linux/amd64 "${opts[@]}" -e JOBS="${JOBS:-8}" -e PYTHONDONTWRITEBYTECODE=1 \
		-v gs-work:/work -v "$HERE:/src:ro" -v "$HERE/../docs:/docs:ro" -v "$HERE/out:/out" gs-os-tools "$@"
}
target() {
	case "$1" in
	test)     run -- python3 -m pytest -q -p no:cacheprovider /src/tests "${@:2}" ;;
	kernel)   run -- sh /src/kernel/build.sh ;;
	uboot)    run -- sh /src/uboot/build.sh ;;
	packages) run -- sh /src/base/build.sh ;;
	image)    run --privileged -- sh /src/image/build.sh ;;
	repo)     run -- sh /src/repo.sh ;;
	all)      for t in kernel uboot packages image; do target $t; done ;;
	*) echo "usage: $0 test|kernel|uboot|packages|image|repo|all" >&2; exit 2 ;;
	esac
}
tools
target "${1:-all}" "${@:2}"
