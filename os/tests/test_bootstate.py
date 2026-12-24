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
