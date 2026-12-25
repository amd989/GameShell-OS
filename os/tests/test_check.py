import pytest
from gsbase import check
from gsbase.check import Result

NAMES = ["temperature", "cooling", "cpu_max", "screen", "keypad", "backlight", "sound", "3d", "wifi", "bluetooth",
         "battery", "games_part", "kernel", "sleep", "failed_units", "memory"]


@pytest.fixture
def root(tmp_path):
    return tmp_path


def put(root, path, text):
    f = root / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)


def zone(root, kind, temp, cooled=True):
    put(root, "sys/class/thermal/thermal_zone0/type", kind + "\n")
    put(root, "sys/class/thermal/thermal_zone0/temp", "%d\n" % temp)
    if cooled:
        put(root, "sys/class/thermal/thermal_zone0/cdev0/type", "cpufreq-cpu0\n")


def get(root, name, failed=()):
    return next(r for r in check.run_all(root, failed_units=lambda: list(failed)) if r.name == name)


def status(root, name):
    return get(root, name).status


def test_every_check_reports_even_on_an_empty_system(root):
    assert [r.name for r in check.run_all(root, failed_units=lambda: [])] == NAMES


def test_missing_heat_sensor_is_bad(root):
    assert status(root, "temperature") == "bad"


def test_temperature_in_range(root):
    zone(root, "cpu-thermal", 48200)
    assert get(root, "temperature") == Result("temperature", "ok", "48 °C")


@pytest.mark.parametrize("temp", [97000, 5000, -20000])
def test_impossible_or_dangerous_temperature_is_bad(root, temp):
    zone(root, "cpu-thermal", temp)
    assert status(root, "temperature") == "bad"


def test_sensor_that_controls_nothing_is_bad(root):
    zone(root, "cpu-thermal", 48200, cooled=False)
    assert status(root, "cooling") == "bad"
    zone(root, "cpu-thermal", 48200)
    assert status(root, "cooling") == "ok"


@pytest.mark.parametrize("boost, limit, note, hot, want", [
    ("0", "1008000", None, 0, "ok"), (None, "1008000", None, 0, "ok"),          # normal; a kernel without the switch
    ("0", "816000", None, 6, "ok"), ("0", "816000", None, 0, "bad"),           # slowed down by heat, or by something else
    ("1", "1200000", 1200, 0, "ok"), ("1", "1392000", 1400, 0, "ok"), ("1", "1104000", 1200, 3, "ok"),
    ("1", "1392000", 1200, 0, "bad"), ("1", "1392000", None, 0, "bad"),        # faster than chosen, or nobody asked
    ("0", "1008000", 1200, 0, "bad")])                                       # chosen, but not switched on
def test_cpu_limit(root, boost, limit, note, hot, want):
    put(root, "sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq", limit + "\n")
    put(root, "sys/devices/system/cpu/cpufreq/policy0/cpuinfo_max_freq", "1392000\n")      # stays there after boost was on once
    put(root, "sys/class/thermal/cooling_device0/type", "cpufreq-cpu0\n"), put(root, "sys/class/thermal/cooling_device0/cur_state", "%d\n" % hot)
    put(root, "sys/class/thermal/cooling_device1/type", "devfreq-gpu\n"), put(root, "sys/class/thermal/cooling_device1/cur_state", "1\n")
    if boost:
        put(root, "sys/devices/system/cpu/cpufreq/boost", boost + "\n")
    if note:
        put(root, "var/lib/gameshell/speed-run.json", '{"mhz": %d, "test": false, "boot": "x"}' % note)
    assert status(root, "cpu_max") == want


@pytest.mark.parametrize("note", ["", "{", "[]", '{"mhz": "fast"}'])
def test_a_damaged_note_about_the_speed_is_none(root, note):
    put(root, "sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq", "1008000\n")
    put(root, "var/lib/gameshell/speed-run.json", note)
    assert status(root, "cpu_max") == "ok"


def test_screen_needs_its_own_size(root):
    put(root, "sys/class/drm/card1-Unknown-1/status", "connected\n")
    put(root, "sys/class/drm/card1-Unknown-1/modes", "640x480\n")
    assert status(root, "screen") == "bad"
    put(root, "sys/class/drm/card1-Unknown-1/modes", "320x240\n")
    assert status(root, "screen") == "ok"


def test_on_a_tv_any_size_is_fine(root):
    put(root, "proc/cmdline", "gs.kernel=new gs.video=hdmi")
    assert status(root, "screen") == "bad"
    put(root, "sys/class/drm/card1-HDMI-A-1/status", "connected\n")
    put(root, "sys/class/drm/card1-HDMI-A-1/modes", "1280x720\n640x480\n")
    assert get(root, "screen") == Result("screen", "ok", "HDMI 1280x720")


def test_backlight_is_only_expected_with_the_built_in_screen(root):
    assert status(root, "backlight") == "bad"
    put(root, "proc/cmdline", "gs.kernel=new gs.video=hdmi")
    assert get(root, "backlight") == Result("backlight", "info", "off, the picture is on HDMI")
    put(root, "proc/cmdline", "gs.kernel=new gs.video=lcd")
    assert status(root, "backlight") == "bad"
    put(root, "sys/class/backlight/gameshell/brightness", "5\n")
    assert status(root, "backlight") == "ok"


def test_keypad_is_found_by_its_usb_id(root):
    put(root, "sys/bus/usb/devices/2-1/idVendor", "4242\n"), put(root, "sys/bus/usb/devices/2-1/idProduct", "e131\n")
    assert status(root, "keypad") == "ok"


def test_no_battery_is_information_not_failure(root):
    put(root, "sys/class/power_supply/axp20x-battery/present", "0\n")
    put(root, "sys/class/power_supply/axp20x-battery/capacity", "100\n")
    assert get(root, "battery") == Result("battery", "info", "not detected")


def test_battery_level(root):
    put(root, "sys/class/power_supply/axp20x-battery/present", "1\n")
    put(root, "sys/class/power_supply/axp20x-battery/capacity", "73\n")
    put(root, "sys/class/power_supply/axp20x-battery/status", "Discharging\n")
    assert get(root, "battery") == Result("battery", "info", "73 %, discharging")


def test_games_part(root):
    assert status(root, "games_part") == "bad"
    (root / "data").mkdir()
    put(root, "proc/mounts", "/dev/mmcblk0p3 /data exfat rw,uid=1000 0 0\n")
    assert status(root, "games_part") == "ok"
    put(root, "proc/mounts", "/dev/mmcblk0p3 /data exfat ro,uid=1000 0 0\n")
    assert get(root, "games_part").detail == "read only"


def test_games_part_shows_why_it_is_missing(root):
    put(root, "run/gs-card.txt", "the card is smaller than 8 GB\n")
    assert get(root, "games_part") == Result("games_part", "bad", "the card is smaller than 8 GB")


@pytest.mark.parametrize("line, result", [("root=x gs.kernel=new y", ("ok", "new")), ("gs.kernel=prev", ("bad", "prev")),
                                          ("root=x", ("bad", "unknown"))])
def test_running_the_previous_kernel_stands_out(root, line, result):
    put(root, "proc/cmdline", line)
    r = get(root, "kernel")
    assert (r.status, r.detail.split()[0].rstrip(":,")) == result


def test_failed_units_are_named(root):
    assert get(root, "failed_units", ["smbd.service"]) == Result("failed_units", "bad", "smbd.service")


def test_unreadable_file_does_not_stop_the_others(root):
    (root / "sys/class/thermal/thermal_zone0/type").mkdir(parents=True)      # a folder where a file should be
    put(root, "sys/class/thermal/thermal_zone0/temp", "garbage")
    put(root, "sys/class/power_supply/axp20x-battery/present", "\xff")
    assert [r.name for r in check.run_all(root, failed_units=lambda: [])] == NAMES


def test_a_broken_check_is_reported_as_bad(root, monkeypatch):
    def boom(ctx): raise RuntimeError("x")
    monkeypatch.setitem(check.CHECKS, "sound", boom)
    assert get(root, "sound") == Result("sound", "bad", "check failed: RuntimeError: x")


@pytest.mark.parametrize("cmdline, kinds, wanted", [("gs.sleep=0.1.0", "s2idle [deep]", ("ok", "deep")), ("gs.kernel=new", "[s2idle]", ("bad", "started the old way"))])
def test_check_says_whether_it_can_sleep(root, cmdline, kinds, wanted):
    put(root, "proc/cmdline", cmdline), put(root, "sys/power/mem_sleep", kinds)
    r = get(root, "sleep")
    assert (r.status, r.detail) == wanted
