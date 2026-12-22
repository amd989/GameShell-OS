#!/bin/sh
# check-modes.sh   git ls-files -s | sh check-modes.sh: refuses programs that git does not mark executable. Windows and
# Docker on it show every file as executable, so there nobody notices; on Linux they do not start.
bad=0
while IFS= read -r line; do
	f=${line#*	}
	case "$line" in 100644*) ;; *) continue ;; esac
	case "$f" in
		*/usr/bin/*|*/usr/sbin/*|*/postinst|*/postrm|os/build.sh|os/deploy.sh)
			echo "$f: not executable. git update-index --chmod=+x \"$f\""; bad=1 ;;
	esac
done
exit $bad
