"""The kernels on the card's first part, and which one to start. U-Boot's side of this is os/uboot/boot.cmd.

kernel/new and kernel/prev each hold zImage, lcd.dtb, hdmi.dtb (optional), release, and "ok" once it has started well.
sleep holds what deep sleep needs: a second boot loader, Crust, the block to wake through, release and "ok". sleep.old is
there only while an update replaces it. sleep1 and sleep2 count the starts of that loader which did not get this far.
Power can go at any moment, so a folder only gets its final name when everything in it is on the card.
"""
import os
import re
import shutil
from pathlib import Path

FILES = ("zImage", "lcd.dtb", "hdmi.dtb")
SET = ("uboot.img", "scp.img", "resume.img")
BOOT, STORE, SLEEP = Path("/boot"), Path("/usr/lib/gs-kernel"), Path("/usr/lib/gs-sleep")
GOOD = Path("/run/gs-boot-ok")                      # this start went well; the helper waits for it before a raised speed


class fs:
    """Every change to the card goes through here, so the tests can cut the power at each one."""
    @staticmethod
    def copy(a, b):
        Path(b).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(a, b)

    @staticmethod
    def write(p, data):
        Path(p).write_bytes(data)

    @staticmethod
    def sync():
        os.sync()

    @staticmethod
    def rename(a, b):
        os.replace(a, b)

    @staticmethod
    def remove_tree(p):
        shutil.rmtree(p)

    @staticmethod
    def unlink(p):
        Path(p).unlink(missing_ok=True)


def _lines(boot):
    f = boot / "gs.txt"
    return f.read_bytes().decode("utf-8", "replace").splitlines() if f.exists() else []


def read_settings(boot):
    pairs = (l.split("=", 1) for l in _lines(boot) if "=" in l and not l.lstrip().startswith("#"))
    return {k.strip(): v.strip() for k, v in pairs}


def write_settings(boot, **changes):
    lines, left = _lines(boot), dict(changes)
    for i, l in enumerate(lines):
        key = l.split("=", 1)[0].strip()
        if "=" in l and key in left:
            lines[i] = "%s=%s" % (key, left.pop(key))
    lines += ["%s=%s" % kv for kv in left.items()]
    fs.write(boot / "gs.tmp", "".join(l + "\r\n" for l in lines).encode())
    fs.sync()
    fs.rename(boot / "gs.tmp", boot / "gs.txt")


def _release(slot):
    f = slot / "release"
    return f.read_text().strip() if f.exists() else None


def _drop(slot):
    """Out of U-Boot's sight in one step, and only then deleted file by file."""
    if slot.exists():
        trash = slot.parent / "trash"
        if trash.exists():
            fs.remove_tree(trash)
        fs.rename(slot, trash)
        fs.remove_tree(trash)


def install_kernel(boot, source, release):
    k = boot / "kernel"
    incoming, new, prev = k / "incoming", k / "new", k / "prev"
    if incoming.exists():
        fs.remove_tree(incoming)
    try:
        for f in FILES:
            if (source / f).exists():
                fs.copy(source / f, incoming / f)
        fs.write(incoming / "release", release.encode())
    except OSError:                 # no room: leave the card as it was
        shutil.rmtree(incoming, ignore_errors=True)
        raise
    fs.sync()
    only = not (prev / "zImage").exists()       # never take the one kernel away, not even for a moment
    if new.exists() and (only or (new / "ok").exists() and _release(new) != release):
        _drop(prev)
        fs.rename(new, prev)
    else:                           # it never started, or it is this very release: "prev" stays the way back
        _drop(new)
    fs.rename(incoming, new)
    fs.sync()
    for t in ("try1", "try2"):
        fs.unlink(boot / t)
    write_settings(boot, kernel="new")
    fs.sync()


def mark_ok(boot, cmdline, release):
    """The system is up: forget the failed starts, and stop trying a kernel that did not make it.

    Also runs at shutdown. An update may have replaced "new" by then, and that one has not had its chance yet."""
    running = "prev" if "gs.kernel=prev" in cmdline.split() else "new"
    _mark_sleep(boot, cmdline, running)
    if running == "prev":
        if (boot / "try2").exists():            # installing a kernel removes it
            proven = (boot / "kernel/new/ok").exists()
            fs.unlink(boot / "kernel/new/ok")
            if not proven:                      # one that worked before may just have lost its power twice: try it again
                write_settings(boot, kernel="prev")
    elif _release(boot / "kernel/new") == release:
        fs.write(boot / "kernel/new/ok", b"")
    for t in ("try1", "try2"):
        fs.unlink(boot / t)
    fs.sync()
    return running


def _mark_sleep(boot, cmdline, running):
    """The same for the second boot loader. Without its two marks U-Boot starts it, with both it does not."""
    ok = boot / "sleep/ok"
    started = next((w.split("=", 1)[1] for w in cmdline.split() if w.startswith("gs.sleep=")), None)
    if started:
        if _release(boot / "sleep") == started and not ok.exists():
            fs.write(ok, b"")
    elif running == "prev" and (boot / "try2").exists():
        pass                                    # four failed starts, the last two without the loader: it was the kernel
    elif (boot / "sleep2").exists() and ok.exists():
        fs.unlink(ok)                           # it may just have lost its power twice: another chance, but only one
    else:
        return
    _clear_sleep(boot)


def _clear_sleep(boot):
    for t in ("sleep1", "sleep2"):
        fs.unlink(boot / t)


def install_sleep(boot, source, release):
    sleep, incoming, old = boot / "sleep", boot / "sleep.new", boot / "sleep.old"
    if _release(sleep) == release and not old.exists() and all(
            (sleep / f).exists() and (sleep / f).read_bytes() == (source / f).read_bytes() for f in SET):
        return
    if incoming.exists():
        fs.remove_tree(incoming)
    try:
        for f in SET:
            fs.copy(source / f, incoming / f)
        fs.write(incoming / "release", release.encode())
    except OSError:                 # no room: leave the card as it was
        shutil.rmtree(incoming, ignore_errors=True)
        raise
    fs.sync()
    if sleep.exists():              # if not, an update was cut between the two renames, and "old" is the one in use
        if old.exists():
            fs.remove_tree(old)
        fs.rename(sleep, old)
    fs.rename(incoming, sleep)
    fs.sync()
    _clear_sleep(boot)
    if old.exists():
        fs.remove_tree(old)
    fs.sync()


def sleeps(root):
    """Did this start come through the second boot loader, so that the GameShell can sleep deeply?"""
    def read(name):
        try:
            return (root / name).read_text()
        except OSError:
            return ""
    return bool(re.search(r"(^| )gs\.sleep=\S", read("proc/cmdline"))) and re.search(r"\bdeep\b", read("sys/power/mem_sleep")) is not None


def retry_sleep(boot, source, release):
    """The player chose Sleep in Settings: the next start tries it again."""
    install_sleep(boot, source, release)
    _clear_sleep(boot)
    fs.sync()


def install_script(boot, source):
    """U-Boot's script; it has to know the same folders as this file."""
    target = boot / "boot.scr"
    if target.exists() and target.read_bytes() == source.read_bytes():
        return
    fs.copy(source, boot / "boot.tmp")
    fs.sync()
    fs.rename(boot / "boot.tmp", target)
    fs.sync()


def main_ok():
    print("running kernel:", mark_ok(BOOT, Path("/proc/cmdline").read_text(), os.uname().release))
    GOOD.touch()
    return 0


def main_install(argv):
    if len(argv) != 1 or not re.fullmatch(r"[\w.+-]+", argv[0]):
        print("usage: gs-kernel-install <release>")
        return 2
    if not os.path.ismount(BOOT):
        # while an image is being put together; the image build fills this part itself
        print("gs-kernel-install: /boot is not mounted, nothing done")
        return 0
    install_kernel(BOOT, STORE / argv[0], argv[0])
    return 0


def main_script():
    """An update must not stop here either: the start script that is there goes on working."""
    if os.path.ismount(BOOT):
        try:
            install_script(BOOT, STORE / "boot.scr")
        except OSError as e:
            print("the start script was not put on the card:", e)
    return 0


def main_sleep():
    """An update must not stop here: without these files the GameShell starts as it always did, only without deep sleep."""
    if os.path.ismount(BOOT) and (SLEEP / "release").exists():
        try:
            install_sleep(BOOT, SLEEP, (SLEEP / "release").read_text().strip())
        except OSError as e:
            print("gs-sleep-install: not put on the card:", e)
    return 0
