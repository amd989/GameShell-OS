from contextlib import suppress
import pytest
from gsbase import bootstate
from gsbase.bootstate import install_kernel, mark_ok, read_settings, write_settings


class PowerCut(Exception):
    pass


@pytest.fixture
def boot(tmp_path):
    b = tmp_path / "boot"
    (b / "kernel").mkdir(parents=True)
    (b / "gs.txt").write_bytes(b"kernel=new\r\ndclk=6\r\nextra=\r\n")
    return b


def source(tmp_path, release):
    d = tmp_path / ("src-" + release)
    d.mkdir(exist_ok=True)
    for f in ("zImage", "lcd.dtb"):
        (d / f).write_text(f + release)
    (d / "config").write_text("not for the boot part")
    return d


def release(boot, slot):
    f = boot / "kernel" / slot / "release"
    return f.read_text() if f.exists() else None


def complete(slot):
    if not (slot / "release").exists():
        return False
    r = (slot / "release").read_text()
    return (slot / "zImage").read_text() == "zImage" + r and (slot / "lcd.dtb").read_text() == "lcd.dtb" + r


def installed(boot, tmp_path, *releases, good=True):
    for r in releases:
        install_kernel(boot, source(tmp_path, r), r)
        if good:
            mark_ok(boot, "gs.kernel=new", r)


def fell_back(boot, running):
    """"new" used up its two starts, so U-Boot started "prev", and the system confirms that."""
    (boot / "try1").touch(), (boot / "try2").touch()
    return mark_ok(boot, "gs.kernel=prev", running)


def test_first_install(boot, tmp_path):
    install_kernel(boot, source(tmp_path, "A"), "A")
    assert complete(boot / "kernel/new") and release(boot, "prev") is None


def test_install_keeps_the_old_kernel(boot, tmp_path):
    installed(boot, tmp_path, "A", "B")
    assert (release(boot, "new"), release(boot, "prev")) == ("B", "A")
    assert complete(boot / "kernel/new") and complete(boot / "kernel/prev")


def test_same_release_twice_keeps_prev(boot, tmp_path):
    installed(boot, tmp_path, "A", "B", "B")
    assert (release(boot, "new"), release(boot, "prev")) == ("B", "A")


def test_a_kernel_that_never_started_does_not_become_the_fallback(boot, tmp_path):
    installed(boot, tmp_path, "A")
    installed(boot, tmp_path, "B", good=False)
    installed(boot, tmp_path, "C", good=False)
    assert (release(boot, "new"), release(boot, "prev")) == ("C", "A")


def test_good_start_clears_the_try_files(boot, tmp_path):
    installed(boot, tmp_path, "A", good=False)
    (boot / "try1").touch(), (boot / "try2").touch()
    assert mark_ok(boot, "quiet gs.kernel=new x", "A") == "new"
    assert not (boot / "try1").exists() and not (boot / "try2").exists()
    assert read_settings(boot)["kernel"] == "new"


def test_failed_new_kernel_is_not_tried_again(boot, tmp_path):
    installed(boot, tmp_path, "A")
    installed(boot, tmp_path, "B", good=False)
    assert fell_back(boot, "A") == "prev"
    assert read_settings(boot)["kernel"] == "prev" and not (boot / "try1").exists()
    assert not (boot / "kernel/new/ok").exists()


def test_next_install_tries_new_again_and_drops_the_broken_one(boot, tmp_path):
    installed(boot, tmp_path, "A")
    installed(boot, tmp_path, "B", good=False)
    fell_back(boot, "A")                                # B failed, A is running
    install_kernel(boot, source(tmp_path, "C"), "C")
    assert read_settings(boot)["kernel"] == "new" and not (boot / "try1").exists()
    assert (release(boot, "new"), release(boot, "prev")) == ("C", "A")


# gs-boot-ok runs a second time at shutdown, when an update may have put another kernel in "new" since the start

@pytest.mark.parametrize("repair", ["B", "C"])
def test_shutdown_after_an_update_on_prev_keeps_the_choice(boot, tmp_path, repair):
    installed(boot, tmp_path, "A", "B")
    fell_back(boot, "A")
    install_kernel(boot, source(tmp_path, repair), repair)
    assert mark_ok(boot, "gs.kernel=prev", "A") == "prev"
    assert read_settings(boot)["kernel"] == "new"


def test_shutdown_without_an_update_stays_on_prev(boot, tmp_path):
    installed(boot, tmp_path, "A")
    installed(boot, tmp_path, "B", good=False)
    fell_back(boot, "A")
    mark_ok(boot, "gs.kernel=prev", "A")
    assert read_settings(boot)["kernel"] == "prev"


def test_shutdown_after_an_update_does_not_confirm_the_kernel_that_never_ran(boot, tmp_path):
    installed(boot, tmp_path, "A")
    install_kernel(boot, source(tmp_path, "B"), "B")
    mark_ok(boot, "gs.kernel=new", "A")                 # A is still the one running
    assert not (boot / "kernel/new/ok").exists()
    install_kernel(boot, source(tmp_path, "C"), "C")
    assert (release(boot, "new"), release(boot, "prev")) == ("C", "A")


def test_settings_keep_unknown_lines_and_line_endings(boot):
    (boot / "gs.txt").write_bytes(b"# my notes\r\ndclk=12\r\nextra=a=b c\r\n")
    write_settings(boot, kernel="prev", dclk="6")
    assert (boot / "gs.txt").read_bytes() == b"# my notes\r\ndclk=6\r\nextra=a=b c\r\nkernel=prev\r\n"
    assert read_settings(boot) == {"dclk": "6", "extra": "a=b c", "kernel": "prev"}


def test_missing_settings_file(boot):
    (boot / "gs.txt").unlink()
    assert read_settings(boot) == {}
    write_settings(boot, kernel="new")
    assert read_settings(boot) == {"kernel": "new"}


def test_kernel_too_big_for_the_space_left_changes_nothing(boot, tmp_path, monkeypatch):
    installed(boot, tmp_path, "A")
    def full(*a): raise OSError(28, "No space left on device")
    monkeypatch.setattr(bootstate.fs, "copy", full)
    with pytest.raises(OSError):
        install_kernel(boot, source(tmp_path, "B"), "B")
    assert release(boot, "new") == "A" and complete(boot / "kernel/new")


STEPS = ("copy", "write", "sync", "remove_tree", "rename", "unlink")


def cut_after(monkeypatch, n):
    """The n-th file operation does not happen, and nothing after it."""
    count = [0]
    for name in STEPS:
        real = getattr(bootstate.fs, name)
        def op(*a, real=real):
            if count[0] >= n:
                raise PowerCut
            count[0] += 1
            return real(*a)
        monkeypatch.setattr(bootstate.fs, name, op)
    return count


@pytest.mark.parametrize("running", ["new", "prev"])
@pytest.mark.parametrize("cut", range(24))
def test_power_cut_at_any_step_leaves_a_bootable_card(boot, tmp_path, cut, running, monkeypatch):
    installed(boot, tmp_path, "A", "B")
    if running == "prev":
        fell_back(boot, "A")
    with monkeypatch.context() as m:
        cut_after(m, cut)
        with suppress(PowerCut):
            install_kernel(boot, source(tmp_path, "C"), "C")
    # U-Boot starts "new" if its zImage is there, else "prev": whatever it can pick must be whole
    slots = [boot / "kernel" / s for s in ("new", "prev") if (boot / "kernel" / s / "zImage").exists()]
    assert slots and all(complete(s) for s in slots)
    install_kernel(boot, source(tmp_path, "C"), "C")    # and the repair after the next boot completes it
    assert release(boot, "new") == "C" and complete(boot / "kernel/new") and complete(boot / "kernel/prev")


@pytest.mark.parametrize("cut", range(24))
def test_power_cut_while_reinstalling_the_only_kernel(boot, tmp_path, cut, monkeypatch):
    installed(boot, tmp_path, "A")                      # a fresh card: there is no "prev" yet
    with monkeypatch.context() as m:
        cut_after(m, cut)
        with suppress(PowerCut):
            install_kernel(boot, source(tmp_path, "A"), "A")
    slots = [boot / "kernel" / s for s in ("new", "prev") if (boot / "kernel" / s / "zImage").exists()]
    assert slots and all(complete(s) for s in slots)


def test_the_cut_test_reaches_the_last_step(boot, tmp_path, monkeypatch):
    installed(boot, tmp_path, "A", "B")
    count = cut_after(monkeypatch, 1000)
    install_kernel(boot, source(tmp_path, "C"), "C")
    assert 5 < count[0] < 24


def test_boot_script_is_replaced_in_one_step(boot, tmp_path, monkeypatch):
    (boot / "boot.scr").write_text("old")
    src = tmp_path / "boot.scr"
    src.write_text("new")
    with monkeypatch.context() as m:
        for cut in range(4):
            cut_after(m, cut)
            with suppress(PowerCut):
                bootstate.install_script(boot, src)
            assert (boot / "boot.scr").read_text() in ("old", "new")
            m.undo()
    bootstate.install_script(boot, src)
    assert (boot / "boot.scr").read_text() == "new"


def test_same_boot_script_is_not_written_again(boot, tmp_path, monkeypatch):
    for f in (boot / "boot.scr", tmp_path / "boot.scr"):
        f.write_text("same")
    count = cut_after(monkeypatch, 1000)
    bootstate.install_script(boot, tmp_path / "boot.scr")
    assert count[0] == 0


def test_two_early_power_cuts_do_not_retire_a_good_kernel(boot, tmp_path):
    installed(boot, tmp_path, "A", "B")
    fell_back(boot, "A")                                        # switched off twice before B could be confirmed
    assert read_settings(boot)["kernel"] == "new" and not (boot / "try1").exists() and not (boot / "try2").exists()
    assert release(boot, "new") == "B"
    mark_ok(boot, "gs.kernel=prev", "A")                        # shutting down changes nothing
    assert read_settings(boot)["kernel"] == "new"
    mark_ok(boot, "gs.kernel=new", "B")
    assert (boot / "kernel/new/ok").exists()


def test_a_good_kernel_that_stopped_working_gets_one_more_chance_only(boot, tmp_path):
    installed(boot, tmp_path, "A", "B")
    fell_back(boot, "A"), fell_back(boot, "A")
    assert read_settings(boot)["kernel"] == "prev"


def test_a_good_start_is_noted_for_the_helper(boot, tmp_path, monkeypatch):
    """Settings > Speed waits for it: a freeze before this would look like a kernel that does not start."""
    good = tmp_path / "gs-boot-ok"
    monkeypatch.setattr(bootstate, "BOOT", boot), monkeypatch.setattr(bootstate, "GOOD", good)
    with monkeypatch.context() as m:
        m.setattr(bootstate, "mark_ok", lambda *a: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            bootstate.main_ok()
    assert not good.exists()
    assert bootstate.main_ok() == 0 and good.exists()


# ---- the second boot loader and Crust, in the folder "sleep"

SET = ("uboot.img", "scp.img", "resume.img")
MARKS = ("sleep1", "sleep2", "try1", "try2")


def a_set(tmp_path, release):
    d = tmp_path / ("sleep-" + release)
    d.mkdir(exist_ok=True)
    for f in SET:
        (d / f).write_text(f + release)
    (d / "release").write_text(release + "\n")
    return d


def install_set(boot, tmp_path, release):
    bootstate.install_sleep(boot, a_set(tmp_path, release), release)


def whole(folder):
    """The release of a set that is all there, as the start script would use it."""
    texts = [(folder / f).read_text() if (folder / f).exists() else None for f in SET]
    for r in "ABC":
        if texts == [f + r for f in SET]:
            return r


def used(boot):
    """What the start script takes: the same choice as in boot.cmd. None: the old way."""
    folder = boot / ("sleep" if (boot / "sleep/uboot.img").exists() else "sleep.old")
    if not all((folder / f).exists() for f in SET):
        return None
    assert whole(folder), "a mixed set"
    return whole(folder)


def mark(boot, *names):
    for n in names:
        (boot / n).touch()


def there(boot):
    return {n for n in MARKS if (boot / n).exists()}


@pytest.mark.parametrize("before", ["A", "between"])
@pytest.mark.parametrize("cut", range(16))
def test_a_power_cut_leaves_a_whole_set(boot, tmp_path, cut, before, monkeypatch):
    install_set(boot, tmp_path, "A")
    mark(boot, "sleep1", "sleep2")                      # A never started
    if before == "between":                             # an earlier update was cut between its two renames
        (boot / "sleep").rename(boot / "sleep.old")
    with monkeypatch.context() as m:
        cut_after(m, cut)
        with suppress(PowerCut):
            install_set(boot, tmp_path, "B")
    assert used(boot) in ("A", "B")
    install_set(boot, tmp_path, "B")                    # and the repair after the next start completes it
    assert used(boot) == "B" and there(boot) == set()
    assert sorted(p.name for p in boot.glob("sleep*")) == ["sleep"]


def test_that_cut_test_reaches_the_last_step(boot, tmp_path, monkeypatch):
    install_set(boot, tmp_path, "A")
    count = cut_after(monkeypatch, 1000)
    install_set(boot, tmp_path, "B")
    assert 5 < count[0] < 16


def test_the_same_set_again_changes_nothing(boot, tmp_path, monkeypatch):
    install_set(boot, tmp_path, "A")
    mark(boot, "sleep1")
    (boot / "sleep/ok").touch()
    count = cut_after(monkeypatch, 1000)
    install_set(boot, tmp_path, "A")
    assert count[0] == 0 and there(boot) == {"sleep1"} and (boot / "sleep/ok").exists()


def test_another_set_gets_two_chances(boot, tmp_path):
    install_set(boot, tmp_path, "A")
    (boot / "sleep/ok").touch()
    mark(boot, "sleep1", "sleep2")
    install_set(boot, tmp_path, "B")
    assert there(boot) == set() and not (boot / "sleep/ok").exists() and used(boot) == "B"


@pytest.mark.parametrize("at", range(3))
def test_no_room_leaves_the_card_as_it_was(boot, tmp_path, monkeypatch, capsys, at):
    """The update goes on, and the GameShell starts as before."""
    install_set(boot, tmp_path, "A")
    real, count = bootstate.fs.copy, [0]

    def copy(a, b):
        count[0] += 1
        if count[0] > at:
            raise OSError(28, "No space left on device")
        real(a, b)
    monkeypatch.setattr(bootstate.fs, "copy", copy)
    monkeypatch.setattr(bootstate, "BOOT", boot), monkeypatch.setattr(bootstate, "SLEEP", a_set(tmp_path, "B"))
    monkeypatch.setattr(bootstate.os.path, "ismount", lambda p: True)
    assert bootstate.main_sleep() == 0
    assert "No space left" in capsys.readouterr().out
    assert used(boot) == "A" and sorted(p.name for p in boot.glob("sleep*")) == ["sleep"]


@pytest.mark.parametrize("why", [OSError(28, "No space left on device"), OSError(30, "Read-only file system")])
def test_no_room_for_the_start_script_does_not_end_the_update(boot, tmp_path, monkeypatch, capsys, why):
    def copy(a, b):
        b.write_bytes(b"half")
        raise why
    (boot / "boot.scr").write_text("the old one"), (tmp_path / "boot.scr").write_text("a new one")
    monkeypatch.setattr(bootstate.fs, "copy", copy)
    monkeypatch.setattr(bootstate, "BOOT", boot), monkeypatch.setattr(bootstate, "STORE", tmp_path)
    monkeypatch.setattr(bootstate.os.path, "ismount", lambda p: True)
    assert bootstate.main_script() == 0
    assert (boot / "boot.scr").read_text() == "the old one" and why.strerror in capsys.readouterr().out


def test_the_set_is_put_on_a_mounted_card_only(boot, tmp_path, monkeypatch):
    monkeypatch.setattr(bootstate, "BOOT", boot), monkeypatch.setattr(bootstate, "SLEEP", a_set(tmp_path, "A"))
    assert bootstate.main_sleep() == 0 and not (boot / "sleep").exists()
    monkeypatch.setattr(bootstate.os.path, "ismount", lambda p: True)
    assert bootstate.main_sleep() == 0 and used(boot) == "A"
    monkeypatch.setattr(bootstate, "SLEEP", tmp_path / "nothing")       # the package is not there
    assert bootstate.main_sleep() == 0 and used(boot) == "A"


@pytest.mark.parametrize("cmdline, before, ok, left, ok_left", [
    ("gs.kernel=new gs.sleep=A", {"sleep1"}, False, set(), True),                   # it works
    ("gs.kernel=new", {"sleep1", "sleep2"}, True, set(), False),                    # it worked before: another chance
    ("gs.kernel=new", {"sleep1", "sleep2"}, False, {"sleep1", "sleep2"}, False),    # it never did: off
    ("gs.kernel=new", {"sleep1"}, True, {"sleep1"}, True),
    ("gs.kernel=prev", {"sleep1", "sleep2", "try1", "try2"}, True, set(), True),    # the kernel was the bad one
    ("gs.kernel=prev", {"sleep1", "sleep2", "try1", "try2"}, False, set(), False),
    ("gs.kernel=prev", {"sleep1", "sleep2"}, False, {"sleep1", "sleep2"}, False),   # prev by choice says nothing about it
])
def test_the_loaders_marks(boot, tmp_path, cmdline, before, ok, left, ok_left):
    installed(boot, tmp_path, "K")
    install_set(boot, tmp_path, "A")
    mark(boot, *before)
    if ok:
        (boot / "sleep/ok").touch()
    for _ in range(2):                                  # at the start, and again when shutting down
        mark_ok(boot, cmdline, "K")
        assert there(boot) == left and (boot / "sleep/ok").exists() == ok_left


def test_a_set_that_an_update_has_replaced_is_not_noted_as_good(boot, tmp_path):
    installed(boot, tmp_path, "K")
    install_set(boot, tmp_path, "B")
    mark_ok(boot, "gs.kernel=new gs.sleep=A", "K")
    assert not (boot / "sleep/ok").exists()


def test_marks_without_a_set_do_no_harm(boot, tmp_path):
    installed(boot, tmp_path, "K")
    mark(boot, "sleep1", "sleep2")
    mark_ok(boot, "gs.kernel=new", "K")
    mark_ok(boot, "gs.kernel=new gs.sleep=A", "K")
    assert not (boot / "sleep").exists()


def test_retry_repairs_and_clears(boot, tmp_path):
    install_set(boot, tmp_path, "A")
    (boot / "sleep/scp.img").write_text("damaged")
    mark(boot, "sleep1", "sleep2")
    bootstate.retry_sleep(boot, a_set(tmp_path, "A"), "A")
    assert used(boot) == "A" and there(boot) == set()
    mark(boot, "sleep1", "sleep2")                      # nothing wrong with the files this time
    bootstate.retry_sleep(boot, a_set(tmp_path, "A"), "A")
    assert there(boot) == set()
