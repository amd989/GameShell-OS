#!/bin/sh
# Runs in the privileged tools container (../build.sh extras-check). Adds and removes every extra on a copy of the
# finished system (/work/os/rootfs, from "image"), with Debian's real packages and ours from /out/packages. The system
# itself is only read: each try is a layer over it. Fails when removing leaves something behind or takes too much, or when
# a program or core does not start in between.
set -e
R=/work/os/rootfs W=/work/os/extras-check
[ -d $R/usr/share/gameshell/menu ] || { echo "no system to try it on: run os/build.sh image" >&2; exit 1; }
mount -t binfmt_misc none /proc/sys/fs/binfmt_misc 2>/dev/null || true
BF=/proc/sys/fs/binfmt_misc/qemu-arm OURS=
[ -e $BF ] || { cat /usr/lib/binfmt.d/qemu-arm.conf > /proc/sys/fs/binfmt_misc/register; OURS=1; }
tidy() {
	grep -o " $W/[^ ]*" /proc/mounts | sort -r | xargs -r umount 2>/dev/null || true
	grep -q " $W/" /proc/mounts || rm -rf $W		# never while something is still mounted in there
	if [ "$OURS" ]; then echo -1 > $BF; fi
}
trap tidy EXIT
grep -q " $W/" /proc/mounts || rm -rf $W
mkdir -p $W

layer() {	# layer <name> <folders below, the upper one first>: a system of its own in $W/<name>/root
	D=$W/$1; mkdir -p $D/up $D/tmp $D/root
	mount -t overlay overlay -o lowerdir=$2,upperdir=$D/up,workdir=$D/tmp $D/root
	mount -t proc proc $D/root/proc; mount --bind /dev $D/root/dev
	mount -t tmpfs tmpfs $D/root/tmp; mount -t tmpfs tmpfs $D/root/run; mkdir -p $D/root/srv/repo; mount --bind /tmp/repo $D/root/srv/repo
}
# what every try needs: our packages as a source, names of the internet, and the lists fetched once
mkdir /tmp/debs; . /src/versions.env
cp /out/packages/gs-extra-*.deb /out/packages/gs-games_${GAMES_VERSION}_all.deb /tmp/debs/
sh /src/repo.sh /tmp/debs /tmp/repo
layer base $R
B=$W/base/root
rm -f $B/etc/resolv.conf; cp /etc/resolv.conf $B/etc/resolv.conf
printf 'Types: deb\nURIs: file:/srv/repo\nSuites: testing\nComponents: main\nSigned-By: /srv/repo/key.asc\n' > $B/etc/apt/sources.list.d/gameshell.sources
echo force-unsafe-io > $B/etc/dpkg/dpkg.cfg.d/quick			# no waiting for the disk: this one is thrown away
printf '#!/bin/sh\nexit 101\n' > $B/usr/sbin/policy-rc.d; chmod 755 $B/usr/sbin/policy-rc.d
chroot $B apt-get -qq update
for d in srv/repo run tmp dev proc ""; do umount $B/$d; done

list() { chroot $1 sh -c "dpkg-query -W -f '\${db:Status-Status} \${Package} \${Version}\n' | grep '^installed'; apt-mark showauto | sed 's/^/automatic /'; ls /usr/share/gameshell/extras 2>/dev/null | sed 's/^/marker /'" | sort; }
try() {		# try <name> <packages...>
	N=$1; shift; D=$W/$N; T=$(date +%s)
	layer $N $W/base/up:$R; cp /src/extras/check.py $D/root/tmp/
	list $D/root > $D/before
	chroot $D/root gs-update extra-size "$@" > $D/size
	chroot $D/root gs-update extra-add "$@" > $D/log 2>&1 || { echo "$N: adding failed"; tail -20 $D/log; return 1; }
	MB=$(du -sm --exclude=$D/up/var/cache --exclude=$D/up/var/lib/apt $D/up | cut -f1)
	chroot $D/root env PYTHONDONTWRITEBYTECODE=1 python3 /tmp/check.py "$@" > $D/works 2>&1 || { echo "$N: does not work"; cat $D/works; return 1; }
	chroot $D/root gs-update extra-remove "$@" >> $D/log 2>&1 || { echo "$N: removing failed"; tail -20 $D/log; return 1; }
	list $D/root > $D/after
	SAME=same; cmp -s $D/before $D/after || { SAME="NOT the same"; diff $D/before $D/after; }
	python3 -c 'import json, sys; s = json.load(open(sys.argv[1])); assert not s["why"] and s["room"], s; print("%-14s download %6.1f MB, on the card %4s MB, %3s s, %s: %s" % (sys.argv[2], s["bytes"] / 1e6, *sys.argv[3:5], sys.argv[5], open(sys.argv[6]).read().strip()))' \
		$D/size $N $MB $(($(date +%s) - T)) "$SAME" $D/works || return 1
	[ "$SAME" = same ]
}
ALL=$(ls /tmp/debs | sed -n 's/^\(gs-extra-[a-z0-9-]*\)_.*/\1/p')
# each has a system of its own, so all run at once (about 100 MB of memory each)
PIDS=; BAD=0
try all $ALL > $W/all.out 2>&1 & PIDS=$!:all
for x in $ALL; do N=${x#gs-extra-}; try $N $x > $W/$N.out 2>&1 & PIDS="$PIDS $!:$N"; done
for p in $PIDS; do wait ${p%%:*} || BAD=1; cat $W/${p#*:}.out; done
if [ $BAD != 0 ]; then echo "something is wrong, see above" >&2; fi
exit $BAD
