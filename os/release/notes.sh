#!/bin/sh
# notes.sh [--testing]   Release notes from commit subjects on stdin (git log --format=%s A..B | sh notes.sh).
# New (feat), Fixed (fix), Other (perf, build, revert); documents, tests, chores and merges are left out.
testing=; [ "$1" = --testing ] && testing=1
subjects=$(cat)
section() {	# section <title> <types...>
	title=$1; shift
	lines=$(printf '%s\n' "$subjects" | while IFS= read -r s; do
		for t in "$@"; do
			case "$s" in "$t:"*|"$t("*"):"*|"$t!:"*) printf -- '- %s\n' "${s#*: }" ;; esac
		done
	done)
	[ -z "$lines" ] || printf '## %s\n\n%s\n\n' "$title" "$lines"
}
[ -z "$testing" ] || printf '**Testing build, not tried by the owner yet.**\n\n'
section New feat
section Fixed fix
section Other perf build revert
