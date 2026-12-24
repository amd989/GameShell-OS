# Stage 6 part 2a: the Speed setting, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Settings > Speed runs the processor at 1200 or 1400 MHz, after a warning and a self-test, and finds its own way
back to normal speed when that goes wrong.

**Architecture:** Kernel gs17 brings four more speeds that stay off until the kernel's `boost` switch is on, and carries
the program that does the test's sums. One new part of the helper, `gshelper/speed.py`, decides once a second which speed
is right and is the only thing that switches it. `gs-update` holds a lock while it works, and the helper stays at normal
speed as long as that lock is held.

**Tech Stack:** Linux 6.18 device tree and cpufreq, C (one small armhf program), Python 3 (asyncio, pygame), systemd,
pytest in the tools container.

**Spec:** `docs/superpowers/specs/2026-12-23-stage-6-speed-design.md` (approved 2026-12-23).

## Global Constraints

- Speeds: 1008 MHz (normal), 1200 MHz (1200000 kHz), 1400 MHz (1392000 kHz). Off by default, no restart to change.
- Voltages: 1104 and 1200 MHz at 1.32 V, 1296 and 1392 MHz at 1.4 V. The regulator's limit stays 1.4 V.
- Self-test: 60 seconds at 1200, 180 seconds at 1400, counted only while the real clock is at that speed; given up after
  twice that time.
- Every start is at normal speed. Raised only when the kernel is noted as good, the launcher is there, no question is open and
  `gs-update` is not working.
- A step of switching that fails puts everything back to normal speed.
- Nobody gets a raised speed without having read: overclocking, at your own risk.
- What is measured on the owner's GameShell is always written with "one GameShell, with a heatsink".
- The chip's serial number is private: never in a log, a document or the repository.
- Versions: `KERNEL_REVISION=gs17`, `BASE_VERSION=0.5.0`, `LAUNCHER_VERSION=0.5.0`. The others stay.
- Tests first, conventional commits, signed, no attribution lines. No em dashes anywhere. No push without the owner's word.
- Raised speeds run on the owner's GameShell only while the owner is there and knows it.

## Review Focus

1. The battery runs out, or the player holds the power button properly, at a raised speed or in a test: that is a proper
   shutdown, and the next start asks nothing. Task 3 `test_an_orderly_end_leaves_no_note`.
2. An update replaces the helper itself while a raised speed is chosen: the new helper stays at normal speed until
   `gs-update` has ended. Task 3 `test_a_new_helper_waits_for_an_update_that_is_still_running`.
3. The kernel refuses one of the steps: the helper does not try again every second. Task 3
   `test_a_step_that_fails_goes_back_and_is_not_repeated`.
4. The test program hangs without an error, or is killed for lack of memory: failed, not passed. Task 4
   `test_a_program_that_ends_or_says_nothing_has_failed`.
5. A player presses MENU, holds B or leaves the GameShell alone during the test: the test goes on or stops cleanly, the
   GameShell does not switch itself off, and the page never stays without a way out. Task 5
   `test_nothing_but_b_does_anything_during_the_test`.

## Files

| File | What it is for |
| --- | --- |
| `os/kernel/dts/sun8i-r16-clockworkpi-cpi3.dts`, `os/kernel/config` | the speeds, slowing down, two governors |
| `os/kernel/speed-test.c` (new) | the sums with known results |
| `os/launcher/gshelper/speed.py` (new) | which speed is right, switching, the notes, the test |
| `os/launcher/gslauncher/pages/speed.py` (new) | the page, the countdown, the questions |
| `os/base/gsbase/update.py`, `bootstate.py`, `check.py` | the lock, "this kernel is good", the self-check |
| `os/probes/heat.py`, `cool_tree.py` (new), `freeze.py` (new) | for the round on the GameShell |

The test program goes into the kernel's package, not the launcher's: that package is built only when `KERNEL_REVISION`
changes, so a newer compiler can never make a published version come out different.

---

### Task 1: Kernel gs17

**Files:**
- Create: `os/kernel/speed-test.c`, `os/probes/cool_tree.py`
- Modify: `os/kernel/dts/sun8i-r16-clockworkpi-cpi3.dts`, `os/kernel/config`, `os/kernel/build.sh`, `os/tools/Dockerfile` (add `libc6-dev-armhf-cross`), `os/versions.env`
- Test: `os/tests/test_kernel_package.py`, `os/tests/test_speed_test.py` (new)

**Interfaces:**
- Produces: `/usr/lib/gs-kernel/<release>/speed-test`, with two uses:
  - `speed-test sums`: the set once on each of the four cores. All agree: prints `<int> <float> <neon> <memory>` (four times 8 hex
    digits), exit 0. Otherwise exit 1.
  - `speed-test run <int> <float> <neon> <memory>`: rounds of about 0.5 s with a pause of 50 ms, all cores together. Prints
    `round <n>` after each. A different sum: prints `wrong <core> <int|float|neon|memory>`, exit 1. Ends with exit 0 when its
    standard input is closed, so it never outlives the helper.
- Produces: `cool_tree.py <in.dtb> <out.dtb>`: every `temperature` of a passive trip 25000 lower, nothing else changed.

- [ ] **Step 1: Failing tests.** In `test_kernel_package.py` add `CPU_FREQ_GOV_POWERSAVE` and `CPU_FREQ_GOV_ONDEMAND` to `WANTED`, and:

```python
def tree(kernel_tree, name):
    return run("dtc", "-q", "-I", "dtb", "-O", "dts", kernel_tree / "usr/lib/gs-kernel" / RELEASE / (name + ".dtb"))


@pytest.mark.parametrize("name", ["lcd", "hdmi"])
def test_faster_speeds_are_off_until_asked_for(kernel_tree, name):
    opps = {int(hz): body for hz, body in re.findall(r"opp-(\d+) \{(.*?)\};", tree(kernel_tree, name).split("opp-table-cpu {")[1].split("\n\t};")[0], re.S)}
    volts = {hz // 10**6: int(re.search(r"opp-microvolt = <(0x[0-9a-f]+)>", b)[1], 16) for hz, b in opps.items()}
    assert {m: v for m, v in volts.items() if m > 1008} == {1104: 1320000, 1200: 1320000, 1296: 1400000, 1392: 1400000}
    assert volts[1008] == 1200000 and {hz // 10**6 for hz, b in opps.items() if "turbo-mode" in b} == {1104, 1200, 1296, 1392}


@pytest.mark.parametrize("name", ["lcd", "hdmi"])
def test_slowing_down_starts_with_the_faster_speeds(kernel_tree, name):
    """At 70 °C only the four new steps; at 75 °C as before, counted from 1008 MHz."""
    zone = tree(kernel_tree, name).split("cpu-thermal {")[1]
    maps, trips = zone.split("trips {")[0], zone.split("trips {")[1]
    trip = {re.search(r"phandle = <(\w+)>", b)[1]: int(re.search(r"temperature = <(\w+)>", b)[1], 16) for b in re.findall(r"cpu[\w-]+ \{(.*?)\};", trips, re.S) if "passive" in b}
    limits = {}
    for body in re.findall(r"map[\w-]+ \{(.*?)\};", maps, re.S):
        t = re.search(r"trip = <(\w+)>", body)[1]
        if t in trip:
            cells = re.search(r"cooling-device = <(.*?)>", body)[1].split()
            limits[trip[t]] = {(int(a, 16), int(b, 16)) for a, b in zip(cells[1::3], cells[2::3])}
    assert limits == {70000: {(0xffffffff, 4)}, 75000: {(4, 0xffffffff)}}


def test_a_cooler_tree_for_trying_it(kernel_tree, tmp_path):
    source = kernel_tree / "usr/lib/gs-kernel" / RELEASE / "lcd.dtb"
    run(sys.executable, SRC / "probes/cool_tree.py", source, tmp_path / "cool.dtb")
    old, new = (run("dtc", "-q", "-I", "dtb", "-O", "dts", f).splitlines() for f in (source, tmp_path / "cool.dtb"))
    changed = [(int(a.split("<")[1][:-2], 16), int(b.split("<")[1][:-2], 16)) for a, b in zip(old, new) if a != b]
    assert len(old) == len(new) and sorted(changed) == [(70000, 45000), (75000, 50000), (85000, 60000)]
```

  `test_speed_test.py` runs the program from the kernel's package with `qemu-arm -L /usr/arm-linux-gnueabihf`:
  `test_sums_are_the_same_every_time` (two runs, same four words matching `[0-9a-f]{8}`);
  `test_the_right_sums_go_on_and_a_closed_input_ends_it` (at least `round 2`, then close stdin, exit 0 within 5 s);
  `test_one_wrong_sum_is_found`, for each of the four places, with that word's last digit changed: `wrong <0-3> <kind>`, exit 1.
- [ ] **Step 2:** Run `bash os/build.sh test /src/tests/test_kernel_package.py /src/tests/test_speed_test.py`. Expected: the new tests skip or fail (there is no gs17 yet).
- [ ] **Step 3: The tree.** In the board's file: four nodes `opp-1104000000`, `opp-1200000000`, `opp-1296000000`, `opp-1392000000` under
  `&cpu0_opp_table`, each with `opp-hz`, `opp-microvolt`, `clock-latency-ns = <244144>` and `turbo-mode`. A trip `cpu-turbo` (70000,
  hysteresis 2000, passive), a map for it over all four processors with `THERMAL_NO_LIMIT 4`, and `map0`'s `cooling-device` replaced
  by `4 THERMAL_NO_LIMIT` for each. A comment says why, in the words of the spec. The TV's tree includes this file.
- [ ] **Step 4: The program**, one C file, no library but libc, `-O2 -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard`: one process for each core,
  tied to it, a barrier in shared memory for rounds and pauses. Whole numbers: a multiply, shift and xor chain. Floating point:
  double multiply-add and square root chain, the sum taken over its bits. NEON: `vmlaq_u32` and `vmlaq_f32` over a small buffer.
  Memory: 4 MB a core, written with a pattern, copied, read back. `build.sh` compiles it into `$P/usr/lib/gs-kernel/$REL/` and names it
  in the copyright file (GPL-3.0).
- [ ] **Step 5:** `KERNEL_REVISION=gs17`, the two governors into `config`, then `bash os/build.sh kernel` in the background.
- [ ] **Step 6:** Run step 2 again. Expected: all pass, 0 skipped. In a container, compare gs16's and gs17's `config`: only the
  version and the two governors differ.
- [ ] **Step 7: Commit** `feat(kernel): add 1200 and 1400 MHz, off until asked for`

---

### Task 2: The base: a good kernel, a lock for updates, the self-check

**Files:**
- Modify: `os/base/gsbase/bootstate.py`, `update.py`, `check.py`, `os/versions.env` (`BASE_VERSION=0.5.0`)
- Test: `os/tests/test_bootstate.py`, `test_update.py`, `test_check.py`

**Interfaces:**
- Produces: `bootstate.GOOD = Path("/run/gs-boot-ok")`, an empty file that `main_ok()` makes after `mark_ok()` returned.
- Produces: `update.LOCK = Path("/run/gs-update/lock")`, held with `flock(LOCK_SH)` by every `gs-update` that changes something.
- Consumes: the helper's command `speed-hold` (task 3) on `update.HELPER = Path("/run/gs-helper/socket")`, answered once the speed is normal.
- Consumes: the helper's note `/var/lib/gameshell/speed-run.json`, `{"mhz": 1200, "test": false, "boot": "<boot id>"}`.

- [ ] **Step 1: Failing tests:**
  - `test_a_good_start_is_noted_for_the_helper`: with `BOOT`, `GOOD` and the command line patched, `main_ok()` makes `GOOD`; when `mark_ok` raises, it does not.
  - `test_normal_speed_before_anything_is_written`: a socket in `tmp_path` that answers after 0.3 s; `with update.normal_speed():` enters only after
    the answer, was asked exactly `{"id": 1, "do": "speed-hold"}`, and during the block `flock(LOCK_EX | LOCK_NB)` on `LOCK` from another open file fails. After the block it works, also when the block raised.
  - `test_without_an_answer_it_switches_boost_off_itself`, for no socket, `{"ok": false}` and silence (`WAIT` patched to 0.2): `BOOST` reads `0` afterwards. A missing `BOOST` file is no error.
  - `test_only_what_changes_something_holds_the_speed`: through `main()` with the workers patched: `install`, `add`, `remove`, `extra-add`, `extra-remove` hold it; `check`, `check --json`, `extra-size` do not.
  - `test_check.py`, replacing `test_normal_cpu_limit`:

```python
@pytest.mark.parametrize("boost, limit, note, hot, want", [
    ("0", "1008000", None, 0, "ok"), (None, "1008000", None, 0, "ok"),          # normal; a kernel without the switch
    ("0", "816000", None, 6, "ok"), ("0", "816000", None, 0, "bad"),           # slowed down by heat, or by something else
    ("1", "1200000", 1200, 0, "ok"), ("1", "1392000", 1400, 0, "ok"), ("1", "1104000", 1200, 3, "ok"),
    ("1", "1392000", 1200, 0, "bad"), ("1", "1392000", None, 0, "bad"),        # faster than chosen, or nobody asked
    ("0", "1008000", 1200, 0, "bad")])                                       # chosen, but not switched on
def test_cpu_limit(root, boost, limit, note, hot, want):
```

- [ ] **Step 2:** Run the three files. Expected: the new tests fail.
- [ ] **Step 3: Implement** `normal_speed()` as a context manager in `update.py` (`WAIT = 10` seconds, `BOOST = Path("/sys/devices/system/cpu/cpufreq/boost")`), used around
  the workers in `main()`. The lock is taken before the helper is asked. `cpu_max(s)` reads `scaling_max_freq`, `boost`, the note and the `cur_state` of the `cpufreq` cooling device.
- [ ] **Step 4:** Run them again. Expected: pass.
- [ ] **Step 5: Commit** `feat(base): updates always run at normal speed`

---

### Task 3: The helper: switching, conditions, notes

**Files:**
- Create: `os/launcher/gshelper/speed.py`
- Modify: `os/launcher/gshelper/main.py`, `os/versions.env` (`LAUNCHER_VERSION=0.5.0`)
- Test: `os/tests/test_helper_speed.py` (new)

**Interfaces:**
- Consumes: `State`, `command`, `OneOf`, `Refused`; `/run/gs-boot-ok`; `/run/gs-update/lock`; the note's path and form of task 2.
- Produces `Speed(state, root=Path("/"), run=_run, write=_write, release=os.uname().release, clock=time.monotonic, sleep=asyncio.sleep)` with:
  - `begin()`: reads the note a former run left, once, before the socket opens. `async settle()`: makes the speed what it should be now. `async run()`: `settle()` every second. `close()`: normal speed, watchdog off, note gone; without waiting for anything.
  - `alone()`: the launcher is gone. `testing: bool`.
  - Commands: `speed` and `speed-ready` (the launcher is there), both answering
    `{"speeds": [{"mhz": 1008, "state": "passed"}, {"mhz": 1200, "state": "new" | "passed" | "failed"}, ...], "chosen": 1008, "news": null | {"what": "asks" | "failed", "mhz": 1200}}`;
    `speed-set` with `mhz=OneOf(1008, 1200, 1400)`, which also answers the question; `speed-seen`; `speed-hold`.
- Constants: `NORMAL = 1008000`, `SPEEDS = {1200: 1200000, 1400: 1392000}`, `NOTE = "var/lib/gameshell/speed-run.json"`.

**The order to raise**, the heart of this task; all of it behind one `asyncio.Lock`:

```python
note on the card (file and folder fsynced) -> watchdog on -> still allowed? ->
    scaling_governor powersave -> boost 1 -> scaling_max_freq <kHz> -> read back: not above -> scaling_governor ondemand
```

To lower: `scaling_governor powersave`, `boost 0`, `scaling_max_freq 1008000`, `scaling_governor schedutil`, watchdog off, note gone. The sysfs steps have no
`await` between them. The watchdog: `busctl set-property org.freedesktop.systemd1 /org/freedesktop/systemd1 org.freedesktop.systemd1.Manager RuntimeWatchdogUSec t 16000000` (or `0`).

- [ ] **Step 1: Failing tests**, with a pretended kernel: `write` keeps the files in `tmp_path`, notes the order, and does what the real one does (`boost 1` sets `scaling_max_freq` to 1392000).
  - `test_the_order_of_raising_and_lowering`: exactly the two lists above; at no moment a limit above the chosen one with a governor other than `powersave`.
  - `test_a_warm_gameshell_may_be_below_but_never_above`: read back 1104000 for 1200 is fine; 1296000 is not, and ends at normal speed.
  - `test_a_step_that_fails_goes_back_and_is_not_repeated`: for each step raising `OSError`: normal speed, no note, watchdog off, `speed-set` refused with "This speed could not be switched on.", and ten more `settle()` write nothing.
  - `test_never_raised_before_everything_is_right`: for each of: no `/run/gs-boot-ok`, no `speed-ready`, lock held, open question, speed not passed, no boost frequencies.
  - `test_an_update_gets_normal_speed_before_its_answer`, `test_the_speed_returns_when_the_lock_is_free`, `test_a_new_helper_waits_for_an_update_that_is_still_running`.
  - `test_an_orderly_end_leaves_no_note`: `close()` at a raised speed; a new `Speed` with another boot id has no news and raises again by itself.
  - `test_a_freeze_asks_once`: a note of another boot, `test: false`: normal speed, `news` is `asks`, also after another restart; `speed-set 1200` uses it again, `speed-set 1008` does not.
  - `test_a_freeze_in_a_test_fails_that_speed_only`: 1200 chosen and passed, note `{"mhz": 1400, "test": true}` of another boot: 1400 `failed`, `news` is `failed`, 1200 comes back by itself.
  - `test_a_restarted_helper_goes_on`: a note of this boot: no news, raised again after `speed-ready`.
  - `test_another_gameshell_or_table_forgets`: another serial number; another `opp-microvolt` of a `turbo-mode` entry; no serial number or only zeros (then nothing is kept over a restart). The older kernel, without such entries, forgets nothing and offers only 1008.
  - `test_the_serial_number_is_stored_as_a_hash_only`.
  - `test_the_launcher_going_away_means_normal_speed`.
- [ ] **Step 2:** Run `bash os/build.sh test /src/tests/test_helper_speed.py`. Expected: fail, no module `gshelper.speed`.
- [ ] **Step 3: Implement.** The state is one entry `speed` in `helper.json`: `{"chip", "table", "chosen", "passed", "failed", "news"}`; `chip` is a SHA-256 of `/proc/device-tree/serial-number`,
  `table` one over `opp-hz` and `opp-microvolt` of the entries with `turbo-mode` in `/proc/device-tree/opp-table-cpu`. After a freeze the state is written first, then the note removed. The lock is tried with `flock(LOCK_EX | LOCK_NB)`.
- [ ] **Step 4: `main.py`:** the part is made and `begin()` called before `helper.listen`; `speed.run()` joins the jobs; `speed.close()` runs in a `finally` around the wait. Extend the existing test that every part is in the list, if there is one; otherwise `test_the_helper_has_the_speed` reads it from the source.
- [ ] **Step 5:** Run again, then all `test_helper_*.py`. Expected: pass.
- [ ] **Step 6: Commit** `feat(helper): switch the processor's speed, and back when it goes wrong`

---

### Task 4: The self-test

**Files:**
- Modify: `os/launcher/gshelper/speed.py`, `tinycloud.py`, `updates.py`, `main.py`
- Test: `os/tests/test_helper_speed.py`, `test_helper_tinycloud.py`, `test_helper_updates.py`

**Interfaces:**
- Consumes: `speed-test` of task 1 at `/usr/lib/gs-kernel/<release>/speed-test`.
- Produces: commands `speed-test` (`mhz=OneOf(1200, 1400)`, answers the seconds: 60 or 180) and `speed-test-stop`. Events, once a second,
  `{"event": "speed-test", "mhz": 1200, "left": 42, "celsius": 58}`, and at the end `{"event": "speed-tested", "mhz": 1200, "result": "passed" | "failed" | "warm" | "stopped"}`.
- Produces: `TinyCloud.testing` and `Updates.testing`, both `lambda: False` until `main.py` sets them.
- `SECONDS = {1200: 60, 1400: 180}`, `SILENT = 10`.

- [ ] **Step 1: Failing tests**, with a pretended program and clock:
  - `test_passed_is_used_at_once`: passed after exactly 60 counted seconds; `chosen` is 1200, the speed is on, the order was: normal speed, everything on the card (`os.sync`), `sums`, note with `test: true`, raise, `run` with those sums.
  - `test_only_time_at_that_speed_counts`: `cpuinfo_cur_freq` at 1200000 for half of the time: passed after 120 s; for a third: `warm` at 120 s, neither passed nor failed.
  - `test_a_program_that_ends_or_says_nothing_has_failed`: `wrong 2 neon`; exit 0 before its time; killed; no `round` for 10 seconds; `sums` that fail at normal speed.
  - `test_what_was_chosen_before_returns_after_a_failure`; `test_b_changes_nothing`; `test_the_launcher_going_away_stops_it`; `test_an_update_over_ssh_stops_it` (`speed-hold` answers only when the program has ended and the speed is normal).
  - `test_it_does_not_start_while_something_is_written`: "An update is running already." (lock held), "New games are being put in place. One moment, please." (`systemctl is-active gs-add.service` says `active` or `activating`), "Please turn TinyCloud off first."
  - `test_nothing_that_writes_starts_during_the_test`: `tinycloud(True)`, `install()`, `extra_add()` are refused with "The speed test is running."; `tinycloud()` without an argument still answers.
  - `test_the_test_writes_nothing`: between raising and the result no file below `var` changes.
- [ ] **Step 2:** Run. Expected: fail. **Step 3:** Implement as one task inside `Speed`, looking at the clock and the program four times a second. The program's input is a pipe that is closed to stop it; killed after 2 s.
- [ ] **Step 4:** Run the three files. Expected: pass.
- [ ] **Step 5: Commit** `feat(helper): test a speed before it is used`

---

### Task 5: The page

**Files:**
- Create: `os/launcher/gslauncher/pages/speed.py`
- Modify: `pages/settings.py` (`("Speed", "speed")` after `("Power Options", "power_options")`), `app.py`, `dialogs.py`, `00_English.ini`, approved pictures that show the list of settings
- Test: `os/tests/test_launcher_speed.py` (new), `test_launcher_settings.py`

**Interfaces:**
- Consumes: the commands and events of tasks 3 and 4.
- Produces: `dialogs.Question(text, yes, do, no="Cancel", title="ConfirmQ", refuse=None)` and `App.ask(..., refuse=None)`: `refuse()` is called when the player says no.

**The words** (all through `tr`; `%s` are the numbers):

| When | Text |
| --- | --- |
| A on an untested or failed speed | "Overclocking, at your own risk. %s MHz is warmer and uses more battery. It can crash games, lose a save or wear the chip out sooner. The GameShell tests itself first, for %s, and may freeze and restart. Go on?" with "1 minute" or "3 minutes". For 1400 the sentence "Not every GameShell can do this." stands before "Go on?" |
| failed | "This GameShell makes mistakes at %s MHz. It stays at the speed it had." |
| warm | "Too warm to finish the test at %s MHz. Let it cool down and try again, or use a lower speed." |
| after a freeze in the test | "The GameShell stopped during the test at %s MHz. That speed is not used." |
| after a freeze later | "The GameShell was not switched off properly while it ran at %s MHz. It is at normal speed now. Use %s MHz again?" Yes, or No |
| older kernel | "This kernel has no other speeds." |
| a download of Warehouse is running | "Please wait until the download is done." |

- [ ] **Step 1: Failing tests:**
  - `test_the_rows`: "1008 MHz (normal)" ticked, "1200 MHz" and "1400 MHz" with "Not tested"; "Failed" and the tick follow the helper's answer.
  - `test_the_warning_comes_before_every_test`: A on "1200 MHz" shows a question that contains "Overclocking, at your own risk" and asks the helper nothing; B leaves it at that; A sends `("speed-test", {"mhz": 1200})`. The text for 1400 fits on the screen: every line of it is drawn.
  - `test_a_passed_speed_and_normal_switch_without_a_question`.
  - `test_the_countdown`: the events show `0:42` and `58 °C`; B sends `speed-test-stop`; "passed" returns to the list with the tick.
  - `test_nothing_but_b_does_anything_during_the_test`: MENU, A, START and the arrows send nothing; `app.idle.busy` is true meanwhile and false after each of the four results, after a refusal and after the helper went away, and each of these leads back to the list.
  - `test_no_test_during_a_download`: with `app.downloads.busy`, the last sentence of the table and no question.
  - `test_the_menu_asks_after_a_freeze`: on `connected` the app asks `speed-ready`; `asks` becomes the question, A sends `speed-set 1200`, B `speed-set 1008`. `failed` is said once and answered with `speed-seen`. During an update or on a page with the keyboard open it waits until Home is seen again.
  - Pictures `speed`, `speed_warning`, `speed_test`, looked at before they are approved.
- [ ] **Step 2:** Run. Expected: fail. **Step 3:** Implement, on the pattern of `power_options.py`; the countdown is a page of its own on top of the list. `python3 /src/tests/sync_words.py` for the English words.
- [ ] **Step 4:** Run all `test_launcher_*.py`. Expected: pass; the changed pictures differ only by the new row.
- [ ] **Step 5: Commit** `feat(launcher): add Settings, Speed, with its warning and test`

---

### Task 6: The guide and the probes

**Files:**
- Modify: `docs/guide.md`, `os/probes/heat.py`, `os/tests/test_release.py`
- Create: `os/probes/freeze.py`, `docs/os/stage-6-speed-checklist.md`
- Test: `os/tests/test_release.py`

- [ ] **Step 1: Failing test:** "Speed" joins `GUIDE` after "Coming from D.E.O.T.", and:

```python
def test_the_guide_warns_about_overclocking():
    part = (DOCS / "guide.md").read_text().split("## Speed")[1].split("\n## ")[0]
    for needed in ("at your own risk", "heatsink", "not proof", "1392", "pull", "apt"):
        assert needed in part, needed
```

- [ ] **Step 2: The guide's section.** In this order: what it is for and how to turn it on; **the warning**: this is overclocking, at your own risk as
  on any device, with what can happen (crashes, a lost save, a hotter and possibly shorter-lived chip, less time on a battery); that ours was tried on
  one GameShell with a heatsink, so yours may get warmer or not take a speed at all, and please tell how it went; what the self-test does,
  and that passing it is not proof: go back to normal when games behave oddly; that 1400 is 1392 MHz; about 40 seconds after a start; slowing down from 70 °C;
  what happens after a freeze, and that pulling the power looks the same; normal speed during updates, but not for `apt` by hand. The measured numbers follow in task 8.
- [ ] **Step 3: `heat.py --speed 1200|1400`.** It asks the helper `speed-ready` over its socket and keeps the connection, because without the launcher the helper goes to normal speed; the speed must have passed its self-test.
  Instead of its own load it runs the kernel's `speed-test`. It writes the real clock (`cpuinfo_cur_freq`) and the rounds done, and passes when: no wrong result, peak at most 95 °C, the speed was reached. Without `--speed` it stays as it is.
- [ ] **Step 4: `freeze.py`.** Needs `--yes`. Runs `os.sync()`, sets `kernel.sched_rt_runtime_us` to -1 and starts one endless process for each core with `SCHED_FIFO` 99, so that systemd cannot answer the watchdog. Nothing on the card changes.
- [ ] **Step 5: The checklist** for the owner, at most ten minutes: the page is clear, the warning can be read, a game at the chosen speed plays and sounds right, the question after the freeze makes sense.
- [ ] **Step 6:** Run `test_release.py`. Expected: pass. **Commit** `docs(speed): explain and warn in the guide`

---

### Task 7: Build it all, and one review

- [ ] **Step 1:** `bash os/build.sh packages`, then the full suite (`suite.sh` of the extras workspace, copied into this plan's). Expected: all pass, 0 skipped.
- [ ] **Step 2:** `git ls-files | sh os/release/check-public.sh`; no em dash in any changed file; `os/build.sh image` and the image tests.
- [ ] **Step 3:** Review of the whole branch by a fresh reviewer, with the Review Focus above. Fix what is critical or important, each with a test first.

Nothing before this step touches the GameShell.

---

### Task 8: On the GameShell, with the owner there

Ask the owner before the first step, and again before the first raised speed. Every step has to pass before the next. Results go into `docs/os/stage-6-speed-decisions.md` with "one GameShell, with a heatsink".

- [ ] **Step 1: gs17 at normal speed.** `os/deploy.sh`, restart. `gs-check` all ok; `scaling_max_freq` 1008000, `boost` 0, 1.2 V, governor `schedutil`; the watchdog can be switched on and off with `busctl` and the GameShell stays up for a minute after each. `heat.py --3d`: as for gs16.
- [ ] **Step 2: Slowing down.** `cool_tree.py` for gs16's and gs17's tree, each put in place of `lcd.dtb` for one start, with the original kept beside it.
  At normal speed gs17 begins to slow down at most one reading later than gs16. Then with gs17's: 1200 and 1400 MHz fall to 1008 MHz and no lower between 45 and 50 °C, below that above 50 °C; the self-test at 1400 ends with a result. The originals back, compared byte for byte.
- [ ] **Step 3: 1200 MHz.** The self-test from the page; `heat.py --speed 1200 --3d 1800`; Virtual Boy and two other slow systems, counted as in stage 6 part 1.
- [ ] **Step 4: 1400 MHz.** The same for 3600 seconds. More rounds than 1200 MHz would do in that hour. **If it fails, stop and ask the owner** whether 1400 MHz is left out or stays with its warning. The power supply is looked at first (900 mA over USB).
- [ ] **Step 5: A freeze.** `freeze.py --yes` at a raised speed: restarts within about 16 seconds, normal speed, the question on the screen. Once more during a self-test: the row says "Failed" and the speed from before returns.
- [ ] **Step 6:** An update from the menu at a raised speed: normal while it runs, the chosen speed again afterwards. Then the owner's checklist.
- [ ] **Step 7:** Numbers into the guide and the decisions, helpers and probes off the GameShell. Commit `docs(speed): what one GameShell with a heatsink showed`. Then superpowers:finishing-a-development-branch. Pushing makes a public pre-release: only on the owner's word.
