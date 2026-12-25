# Stage 6 part 2c: Sleep, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A short press of the power button puts the GameShell into deep sleep from anywhere, a game included, and another
press brings everything back as it was.

**Architecture:** A new package, `gs-sleep`, carries a second boot loader and Crust. The start script on the card starts that
loader from a file and falls back to the old way by itself. In the running system one new part of the helper,
`gshelper/sleep.py`, decides when to sleep and in which order, and `gshelper/suspend.py` is the only thing that touches the
hardware for it. The menu only asks the helper and shows what it says.

**Tech Stack:** U-Boot 2026.07, Crust 499a362645 (or1k), U-Boot shell script, Linux 6.18 device tree, Python 3 (asyncio,
pygame), systemd 257, pytest in the tools container.

**Spec:** `docs/superpowers/specs/2026-12-24-stage-6-sleep-design.md` (approved 2026-12-24).

## Global Constraints

- The boot loader at the start of the card is never written. Everything new is a file on the card's first part.
- Sleeping is refused at 5 percent or less without a charger. The look at the battery asleep comes every 30 minutes (1800 s).
- A press within 2 seconds of waking does nothing. A refusal blinks the green light quickly for 2 seconds.
- Crust restarts the GameShell 25 seconds, by its own slow clock, after a wake that the system did not report (measured: about 36). The chip's watchdog in the start: 16 s.
- Two failed starts in a row: the old way. Two failed wakes in a row: the button shuts down.
- Light sleep is never used in place of deep sleep.
- Only the power button and the clock may wake it.
- Registers: report `0x01f00110` = `0x600d600d`; sign of a failed wake `0x01f00114` = `0xbad5eeb0`; start block at `0x47c00`;
  Crust at `0x50000`; messages at `0x53e00`.
- Crust: `https://codeload.github.com/crust-firmware/crust/tar.gz/499a362645e6ce6ac1fd8ea8d0f25d4df6690688`, sha256
  `57e7d2993ad63845b33185f94b7a4ab9cc5228ecc2f0377e58f79d4ead7bb8d7`. New in the tools image, from Debian: `gcc-or1k-elf`,
  `binutils-or1k-elf`. Nothing else is downloaded.
- Versions: `SLEEP_VERSION=0.1.0` (new), `KERNEL_REVISION=gs18`, `BASE_VERSION=0.6.0`, `LAUNCHER_VERSION=0.7.0`,
  `GAMES_VERSION=0.4.2`. The others stay.
- What is measured is written with "one GameShell, without a battery".
- The chip's serial number and the copy of its start code (`brom.bin`) never go into the repository or a log.
- Tests first, conventional commits, signed, no attribution lines. No em dashes anywhere. No push without the owner's word.
- The owner is told before anything runs on their GameShell. A wake that fails in Task 1 or in the 100 sleeps of Task 9 stops
  the release until its cause is known.

## Review Focus

1. The player holds the button for three seconds to wake it: it stays awake, and letting go is not a new press. Task 5
   `test_a_long_waking_press_does_not_send_it_back`.
2. The player changes their mind and presses again while it is still going to sleep: it ends up awake. Task 5
   `test_a_second_press_on_the_way_down_wakes`.
3. MENU was held at the moment it fell asleep: the game is not ended after waking. Task 7
   `test_a_menu_press_from_before_the_sleep_is_forgotten`.
4. The button is pressed while the screen is dark, or while "System shutdown in" counts: after waking the screen is on and the
   countdown is gone. Task 6 `test_waking_ends_the_countdown_and_the_dark`.
5. The card's first part is full or cannot be written when the update comes: the update still finishes, and the GameShell starts
   the old way. Task 3 `test_no_room_leaves_the_card_as_it_was`.

## Files

| File | What it is for |
| --- | --- |
| `os/sleep/build.sh`, `config`, `resume.S`, `uboot/*.patch`, `crust/config`, `crust/*.patch` (new) | the three files and their package |
| `os/uboot/boot.cmd` | runs twice, falls back |
| `os/base/gsbase/bootstate.py`, `os/base/files/usr/sbin/gs-sleep-install` (new) | the set on the card and its marks |
| `os/kernel/dts/sun8i-r16-clockworkpi-cpi3.dts` | the green light stays on |
| `os/launcher/gshelper/suspend.py` (new) | registers, button, alarm, stopping programs, the kernel's sleep |
| `os/launcher/gshelper/sleep.py` (new) | when, in which order, what is remembered |
| `os/launcher/gslauncher/pages/sleep.py`, `power_button.py` (new), `power.py`, `app.py` | entry, setting, messages |
| `os/games/gsgames/play.py` | finds the keypad again |
| `os/base/gsbase/check.py`, `os/launcher/gslauncher/pages/about.py` | say whether this start can sleep |
| `os/probes/sleep_round.py` (new) | the round on the GameShell |

`gs-sleep` is a package of its own, built again only when `SLEEP_VERSION`, `CRUST_*` or `UBOOT_*` change, like the kernel. A newer
compiler can then never make a published version come out different. `gs-base` depends on it, so a normal update brings it.

---

### Task 1: The clean boot loader and Crust, proven on the device

**Files:**
- Create: `os/sleep/build.sh`, `os/sleep/config`, `os/sleep/resume.S`, `os/sleep/uboot/0001-psci-1.1-definitions.patch`,
  `os/sleep/uboot/0002-psci-over-scpi.patch`, `os/sleep/uboot/0003-r16-deep-sleep.patch`, `os/sleep/crust/config`,
  `os/sleep/crust/0001-a33-keep-the-processor-block-out-of-reset.patch`, `os/sleep/crust/0002-restart-when-nobody-reports.patch`
- Modify: `os/tools/Dockerfile`, `os/build.sh` (target `sleep`, also in `all` after `uboot`, in the usage line, and `-e GS_TWICE`),
  `os/versions.env`
- Test: `os/tests/test_sleep_build.py`

**Interfaces:**
- Produces: `/out/sleep/uboot.img` (legacy image, standalone, load and entry `0x4a000000`), `scp.img` and `resume.img` (legacy
  images, type firmware, so that `iminfo` checks them), `uboot.elf`, `scp.elf`. The new loader sets `gs_sleep` to `SLEEP_VERSION`
  before its start script runs (`CONFIG_PREBOOT`).

The recipe is in `.superpowers/sdd/2026-12-24-deep-sleep-trial/build-uboot.sh` and `build-crust.sh`. Its Python edits become the
patches above, without every write to `0x01f00110..0x01f0011c`, without `crust-notes.py`'s sums, steps and ways, and without
`CONFIG_DEBUG_RECORD_STEPS`. Patches 0001 and 0002 keep Samuel Holland's name and the Armbian origin in their headers.

- [ ] **Step 1: Write the failing tests**

```python
OUT = Path("/out/sleep"); pytestmark = pytest.mark.skipif(not OUT.exists(), reason="run os/build.sh sleep first")

def test_each_image_is_whole():            # mkimage -l exits 0 for all three; names and types as in Interfaces
def test_nothing_of_the_trial_is_left():   # b"SCP" step names, "deep 1", 0xa1000000.. notes: no source line in os/sleep names
    text = "".join(f.read_text() for f in (SRC / "sleep").rglob("*") if f.is_file())
    assert "DEBUG_RECORD_STEPS=y" not in text and "0x01f0011c" not in text and "0xc0de0000" not in text
def test_crust_has_no_serial_port():       # .config: "# CONFIG_SERIAL is not set"; the port's pins are the card's
def test_the_loader_says_which_one_it_is():
    assert b"setenv gs_sleep " + VERSIONS["SLEEP_VERSION"].encode() in (OUT / "uboot.img").read_bytes()
def test_the_sizes_fit():                  # scp payload <= 0x3e00 (messages begin at 0x53e00), resume payload == 0x400
def test_two_builds_are_the_same():        # with GS_TWICE=1 build.sh builds a second time into /out/sleep/twice; skipped without it
```

- [ ] **Step 2: Run them:** `bash os/build.sh test /src/tests/test_sleep_build.py`. Expected: skipped, then failing once
  `os/build.sh sleep` exists and writes nothing.
- [ ] **Step 3: Write the patches, `config`, `resume.S` and `build.sh`.** `build.sh` fetches and checks the two archives like
  `uboot/build.sh`, uses `SOURCE_DATE_EPOCH=1798000000` for both programs and `mkimage`, and the board's `uboot/config`,
  `uboot/patches/*` and tree first, then its own. `config` adds `CONFIG_ARMV7_PSCI_1_1=y`, `CONFIG_USE_PREBOOT=y` and the
  `CONFIG_PREBOOT` line. `resume.S` is only the jump to `psci_cpu_entry`. In Crust patch 0002: on the way to sleep the report
  register is set to 0; after waking, 25 s (by Crust's clock, really about 36) without `0x600d600d` writes the sign and restarts.
- [ ] **Step 4: Build and test.** `GS_TWICE=1 bash os/build.sh sleep && bash os/build.sh test /src/tests/test_sleep_build.py`. Expected: PASS.
- [ ] **Step 5: On the owner's GameShell, after telling them (design, step 0).** The trial's own start script and `trial.py`
  carry the new files, with `gs_sleep` in place of `deep` and the images' 64-byte headers taken off. Ten sleeps of 60 s by the clock.
  Expected: 10 of 10 wake; the same process ids for the menu; `health.sh` all good. Then one sleep without a report. Expected: a
  restart by itself, and register `0x01f00114` reads `bad5eeb0`. Then `trial.py undo`, and the start script's sha256 is the old one.
- [ ] **Step 6: Commit** `feat(sleep): build a boot loader and Crust for deep sleep`

**If step 5 fails, stop here** and look for the cause (superpowers:systematic-debugging). Nothing later is built before it passes.

---

### Task 2: The start script runs twice

**Files:**
- Modify: `os/uboot/boot.cmd`
- Test: `os/tests/test_boot_script.py`

**Interfaces:**
- Consumes: the images and `gs_sleep` from Task 1.
- Produces: on the card's first part the folders `sleep` and `sleep.old` with `uboot.img`, `scp.img`, `resume.img`; the marks
  `sleep1` and `sleep2`; on the kernel's command line `clk_ignore_unused gs.sleep=<version>` when started the new way.

- [ ] **Step 1: Write the failing tests.** `boot()` gets the second pass through `env="setenv gs_sleep 0.1.0; setenv sram 4000000;
  setenv cpus 5000000; setenv dog 5100000; "`. New helper `with_sleep(tmp_path, *marks, folder="sleep", without=None, broken=None)`.

```python
@pytest.mark.parametrize("marks, left, new_way", [
    ((), {"sleep1"}, True), (("sleep1",), {"sleep1", "sleep2"}, True), (("sleep1", "sleep2"), {"sleep1", "sleep2", "try1"}, False)])
def test_the_new_way_is_tried_twice(...)            # new way: "Booting kernel from Legacy Image" and no try1
@pytest.mark.parametrize("missing", ["uboot.img", "scp.img", "resume.img"])
def test_a_missing_file_starts_the_old_way(...)     # "gs: kernel=new", no sleep1, "gs.sleep" not in the command line
def test_the_folder_of_before_is_used_when_the_new_one_is_not_there(...)
def test_a_damaged_loader_starts_the_old_way_at_once(...)   # bootm refuses; watchdog off again; kernel starts; sleep1 stays
def test_the_watchdog_runs_only_until_the_kernel(...)       # md.l of dog+18: b1 at the hand-over, 0 before "gs: tree="
def test_the_second_pass_starts_crust(...)          # md.l: 04000100: 00003fc0, 04000e00: 00003c80, 04010000 = scp's first word,
                                                    # 05000000: 00000001; "clk_ignore_unused gs.sleep=0.1.0"; no try1
@pytest.mark.parametrize("which", ["scp.img", "resume.img"])
def test_damaged_crust_means_the_old_way_next(...)  # second pass: sleep2 written, reset asked for, kernel not started
def test_extra_still_counts_last(...)
```

- [ ] **Step 2: Run:** `bash os/build.sh test /src/tests/test_boot_script.py`. Expected: the new tests FAIL, the old ones pass.
- [ ] **Step 3: Write it.** After `part` and the mark byte are set, before `gs.txt` is used:

```
# Deep sleep needs a newer boot loader than the one on the card, which is never touched. So this script runs twice: the first
# time it starts the new loader from a file, the second time (gs_sleep is set) it starts Crust and goes on to the kernel.
# sleep1 and sleep2 count the starts of it that the system has not confirmed: after two of those, the old way.
test -n "${sram}" || setenv sram 40000
test -n "${cpus}" || setenv cpus 1f01c00
test -n "${dog}" || setenv dog 1c20ca0
setexpr dogctl ${dog} + 10; setexpr dogcfg ${dog} + 14; setexpr dogmode ${dog} + 18
setenv set sleep
test -e ${part} sleep/uboot.img || setenv set sleep.old
setenv deep
if test -n "${gs_sleep}"; then
	setenv crust bad
	if load ${part} ${kernel_addr_r} ${set}/resume.img && iminfo ${kernel_addr_r}; then
		setexpr from ${kernel_addr_r} + 40; setexpr to ${sram} + 7c00
		cp.l ${from} ${to} 100
		if cmp.l ${from} ${to} 100 && load ${part} ${kernel_addr_r} ${set}/scp.img && iminfo ${kernel_addr_r}; then
			setexpr words ${filesize} - 3d; setexpr words ${words} / 4; setexpr to ${sram} + 10000
			cp.l ${from} ${to} ${words}
			if cmp.l ${from} ${to} ${words}; then setenv crust ok; fi
		fi
	fi
	(the 14 jumps, as in the trial's boot.cmd, then mw.l ${cpus} 1 and deep="clk_ignore_unused gs.sleep=${gs_sleep}";
	 when crust is bad: write sleep2, say "gs: crust ${crust}", reset)
elif test -e ${part} ${set}/uboot.img && test -e ${part} ${set}/scp.img && test -e ${part} ${set}/resume.img && test ! -e ${part} sleep2; then
	(write sleep1, or sleep2 when sleep1 is there; dogcfg=1, dogmode=b1, dogctl=14af; load uboot.img; autostart yes; bootm;
	 when that comes back: dogmode=0)
fi
```

  `try1`/`try2` are written only when `gs_sleep` is empty. `${deep}` goes into `bootargs` before `${extra}`. The last thing before
  `bootz` is `mw.l ${dogmode} 0`.
- [ ] **Step 4: Run all tests of the file.** Expected: PASS, the old ones unchanged.
- [ ] **Step 5: Commit** `feat(boot): start a second boot loader from a file, with a way back`

---

### Task 3: The set on the card, its package, and the release

**Files:**
- Create: `os/base/files/usr/sbin/gs-sleep-install`
- Modify: `os/base/gsbase/bootstate.py`, `os/base/gsbase/update.py` (the restart line), `os/base/build.sh`, `os/sleep/build.sh`
  (package), `os/image/build.sh`, `os/release/plan.py`, `os/release/sources.sh`, `.github/workflows/build.yml`, `os/versions.env`
- Test: `os/tests/test_bootstate.py`, `test_release.py`, `test_image.py`, `test_update.py`

**Interfaces:**
- Produces, in `gsbase.bootstate`: `SLEEP = Path("/usr/lib/gs-sleep")`; `install_sleep(boot, source, release)`;
  `retry_sleep(boot, source, release)` (puts a damaged set right, then removes the marks); `main_sleep() -> int`;
  `mark_ok(boot, cmdline, release)` as before, now with the loader's marks. The file `sleep/ok` means "has started well".
  The package holds `/usr/lib/gs-sleep/{uboot.img,scp.img,resume.img,release}`.

- [ ] **Step 1: Write the failing tests** (the power-cut fixture of `test_bootstate.py` is used for the first)

```python
def test_a_power_cut_leaves_a_whole_set(...)        # cut at every fs call: "sleep" or "sleep.old" is complete, old or new, never mixed
def test_the_same_set_again_changes_nothing(...)    # marks and ok stay, no fs call
def test_another_set_gets_two_chances(...)          # sleep1, sleep2 and ok are gone
def test_no_room_leaves_the_card_as_it_was(...)     # OSError at each copy: old set stays; main_sleep() says so and returns 0
@pytest.mark.parametrize("cmdline, marks, ok, marks_left, ok_left", [
    ("gs.kernel=new gs.sleep=0.1.0", {"sleep1"}, False, set(), True),               # it works
    ("gs.kernel=new", {"sleep1", "sleep2"}, True, set(), False),                    # it worked before: another chance
    ("gs.kernel=new", {"sleep1", "sleep2"}, False, {"sleep1", "sleep2"}, False),    # it never did: off
    ("gs.kernel=new", {"sleep1"}, True, {"sleep1"}, True),
    ("gs.kernel=prev", {"sleep1", "sleep2", "try1", "try2"}, True, set(), True)])   # the kernel was the bad one
def test_the_loaders_marks(...)
def test_a_set_that_an_update_has_replaced_is_not_noted_as_good(...)   # gs.sleep=0.0.9, sleep/release 0.1.0: no ok
def test_retry_repairs_and_clears(...)
# test_release.py: "gs-sleep" is a part; a new SLEEP_VERSION, CRUST_SHA256 or UBOOT_VERSION rebuilds it; its files are the package
#   and gs-sleep-changes-<version>.tar.xz; build.yml does not compare it as "fresh"
# test_image.py: the image's first part holds sleep/{uboot.img,scp.img,resume.img,release}
# test_update.py: a planned gs-sleep asks for a restart, as gs-kernel does
```

- [ ] **Step 2: Run the four files.** Expected: the new tests FAIL.
- [ ] **Step 3: Implement.** Order in `install_sleep`: copy to `sleep.new`, sync, remove `sleep.old`, rename `sleep` to `sleep.old`,
  rename `sleep.new` to `sleep`, sync, remove the marks, remove `sleep.old`, sync. The start script uses `sleep.old` in the moment
  between the two renames. `main_sleep()` does nothing while `/boot` is not mounted, as `main_script()`; the image build calls
  `install_sleep` itself. `gs-base`: `Depends: gs-sleep`; its postinst calls `main_sleep()` after `main_script()`. The postinst of
  `gs-sleep` calls `gs-sleep-install` if it is there. `sources.sh` adds Crust's archive and `os/sleep` as `gs-sleep-changes`.
  `build.yml` runs `os/build.sh sleep` before `packages`.
- [ ] **Step 4: Run them, then the whole suite.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(sleep): carry the second boot loader in a package and keep its marks`

---

### Task 4: The green light stays on (kernel gs18)

**Files:** Modify `os/kernel/dts/sun8i-r16-clockworkpi-cpi3.dts`, `os/versions.env`. Test: `os/tests/test_kernel_package.py`.

- [ ] **Step 1: Failing test:** in both trees the node `led-power` has `retain-state-suspended`.
- [ ] **Step 2: Add the line, `KERNEL_REVISION=gs18`, build the kernel in the background** (`bash os/build.sh kernel`).
- [ ] **Step 3: Run the file.** Expected: PASS.
- [ ] **Step 4: Commit** `feat(kernel): leave the green light on during sleep`

---

### Task 5: The helper goes to sleep and wakes

**Files:**
- Create: `os/launcher/gshelper/suspend.py`, `os/launcher/gshelper/sleep.py`
- Modify: `os/launcher/gshelper/main.py`, `speed.py` (`asleep`), `power.py` (`hurry`)
- Test: `os/tests/test_helper_suspend.py`, `os/tests/test_helper_sleep.py`, `test_helper_speed.py`, `test_helper_hardware.py`

**Interfaces:**
- Consumes: `bootstate.retry_sleep` and `gs.sleep=` (Tasks 2, 3).
- Produces `suspend.Machine(root=Path("/"), run=_run)`:
  - `deep() -> bool`: `gs.sleep=` on the command line and `deep` in `/sys/power/mem_sleep`
  - `async stop()`, `async go_on()`: `systemctl service-watchdogs no`, then `systemctl freeze gs-launcher.service user@1000.service`
    (the game runs inside the first, music and sound in the second); back: thaw in the opposite order, `service-watchdogs yes`
    10 seconds later. Each `systemctl` gets 5 seconds, then `OSError`.
  - `only_button()`: `disabled` into `device/power/wakeup` of every `/sys/class/wakeup/*` except `1f00000.rtc` and `axp221-pek`
  - `alarm(seconds: int | None)`, `rang() -> bool`: `/sys/class/rtc/rtc0/wakealarm`, and `since_epoch` at or past it
  - `sleep()`: writes `deep` to `mem_sleep` and `mem` to `state`, blocks, then writes the report. The report is the first thing after it.
  - `report()`, `failed() -> bool`: the registers through `/dev/mem`; `failed()` also clears the sign
  - `presses() -> list[int]`: what the key `axp20x-pek` said since the last call, 1 down and 0 up; `fileno()`
  - `take()`, `drop()`: the button's lock, a child `systemd-inhibit --what=handle-power-key --mode=block --who=GameShell --why=Sleep cat`
    whose input the helper holds, so the lock goes with the helper however that ends
- Produces `sleep.Sleep(state, power, screen, speed, machine, root, clock, nap, sync)` with `begin()`, `async follow()`, and the commands
  - `sleep` (answers `True` once it is on its way, or refuses with a sentence)
  - `power-button`, `to=OneOf("sleep", "off")`, answers `{"restart": bool}`
  - `sleep-state` → `{"can": bool, "button": "sleep" | "off", "news": "" | "new" | "failed" | "twice" | "empty"}`; `sleep-seen`
  - events `{"event": "awake", "error": "" | sentence}` and `{"event": "sleep-refused", "why": sentence, "at": time.monotonic()}`
- Produces `Speed.asleep = False` (while true, `_wanted()` is `None`), `Power.hurry(seconds)`.

- [ ] **Step 1: Write the failing tests for the machine** (files under `tmp_path`, `run` records)

```python
def test_only_a_start_with_crust_can_sleep_deeply(...)
def test_the_watchdogs_are_off_before_anything_is_stopped(...)      # order of the commands, both ways
def test_everything_but_button_and_clock_is_taken_off(...)          # musb, serial0-0, battery, usb, alarmtimer: "disabled"
def test_the_report_comes_right_after_waking(...)                   # also when the kernel refused with EBUSY
def test_the_sign_is_read_once(...)
def test_the_lock_ends_with_the_helper(...)                         # a real child with `cat`: closing its input ends it
```

- [ ] **Step 2: Write the failing tests for the order and the rules** (`Pretend` machine that records and can be told what happens)

```python
def test_the_order(...)
    assert pretend.order == ["stop", "speed normal", "sync", "note", "only_button", "alarm 1800", "sleep", "alarm None",
                             "drop note", "speed back", "go_on", "screen on", "awake"]
def test_a_press_acts_when_the_button_is_let_go(...)
def test_a_press_within_two_seconds_of_waking_does_nothing(...)
def test_a_long_waking_press_does_not_send_it_back(...)             # down at 0.1 s, up at 3 s; a release without a press likewise
def test_a_second_press_on_the_way_down_wakes(...)                  # pressed during "sync": no "sleep", everything goes on
@pytest.mark.parametrize("reason, sentence", [
    ("update", "An update is being installed. One moment, please."), ("speed test", "The speed test is running."),
    ("5 percent", "The battery is nearly empty. Save your game or charge."), ("old way", "Sleep is not available. See Settings, Power Button.")])
def test_refusals(...)                                              # nothing was stopped, hurry(2), the event says why and when
def test_five_percent_on_the_charger_sleeps(...)
def test_no_battery_no_alarm(...)
def test_the_clock_looks_at_the_battery_and_sleeps_on(...)          # 60 %, three times: never "go_on", never "screen on"
def test_a_charger_pulled_while_asleep(...)                         # 5 % charging, then 4 % not: "go_on", poweroff, news "empty", no note
def test_a_press_during_the_look_wakes_for_good(...)
def test_in_doubt_it_was_the_button(...)                            # rang() False and no press read
def test_a_kernel_that_refuses(...)                                 # OSError three times a second apart: awake, "The GameShell could not go to sleep."
def test_a_failed_wake_is_said_once(...), test_two_in_a_row_give_the_button_back(...)   # state: button "off"; choosing Sleep clears it
def test_a_good_wake_in_between_starts_counting_again(...)
def test_power_cut_while_asleep_says_nothing(...)                   # note, no sign
def test_a_sign_without_a_note_is_nothing(...)
def test_a_helper_that_was_killed_in_between(...)                   # note of this very start: report, go_on, speed, note away
def test_the_lock_follows_the_choice(...)                           # taken: chosen and possible; dropped: "off", old way, after two failures
def test_choosing_sleep_after_an_old_start(...)                     # retry_sleep called, {"restart": True}
def test_new_is_said_once_and_only_where_it_works(...)
```

- [ ] **Step 3: Run both files.** Expected: FAIL.
- [ ] **Step 4: Implement.** `sleep()` of the machine runs in `asyncio.to_thread`. The note is
  `var/lib/gameshell/sleep.json`, `{"boot": <boot id>}`, written like the one of Speed. Before `sleep` the light is switched on and the
  screen off. `run/gs-sleep-test.json`, which only root can write and which is gone after a restart, may name `battery`, `every`,
  `looks` (that many looks, then as if the button was pressed) and `silent` (no report); it is for Task 9.
- [ ] **Step 5: Run them, then the whole suite.** Expected: PASS.
- [ ] **Step 6: On the GameShell, after telling the owner:** a throwaway unit with `WatchdogSec=5` that is frozen for 12 s with
  `service-watchdogs no` lives on, and `systemd-inhibit --what=handle-power-key` keeps a press from shutting it down. Expected: both.
- [ ] **Step 7: Commit** `feat(helper): deep sleep on the power button`

---

### Task 6: Home, Power OFF, the setting and the messages

**Files:**
- Create: `os/launcher/gslauncher/pages/sleep.py`, `pages/power_button.py`, `.../menu/990_Sleep.page` (holds `sleep`),
  `skins/default/Menu/GameShell/Sleep.png` (80 x 80, ours, a moon in the style of its neighbours)
- Modify: `pages/power.py`, `pages/settings.py`, `app.py`, `pages/about.py`, `os/base/gsbase/check.py`, the ten files in `langs/`
- Test: `os/tests/test_launcher_sleep.py`, `test_launcher_menu.py`, `test_launcher_settings.py`, `test_check.py`

**Interfaces:** Consumes the commands and events of Task 5. `990_` sorts between `98_TinyCloud` and `99_PowerOFF`.

- [ ] **Step 1: Write the failing tests**

```python
def test_sleep_stands_right_before_power_off(...)
def test_power_off_offers_sleep(...)                 # hints: Y Sleep, X Reboot, B Cancel, A Shutdown, and they fit in 320
def test_the_setting(...)                            # rows "Sleep", "Shut down", the tick; below Power Options
def test_after_an_old_start_the_row_says_so(...)     # "Sleep (needs a restart)", then "Restart now?"; B leaves the choice
def test_each_message_is_said_once_on_home(...)      # the four of news, then "sleep-seen"; never over another message
def test_waking_ends_the_countdown_and_the_dark(...)
def test_a_refusal_from_a_game_is_not_said_an_hour_later(...)       # older than 5 s: nothing
def test_all_messages_fit_in_every_language(...)
def test_check_and_about_say_whether_it_can_sleep(...)              # "ok deep", "bad started the old way"; About: "Sleep: deep" / "not available"
```

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement**, with these sentences:
  - new: "The power button now puts the GameShell to sleep. To switch it off, choose Power OFF in the menu. You can change this in
    Settings, Power Button."
  - failed: "The GameShell did not wake up properly and restarted."
  - twice: "The GameShell did not wake up properly and restarted. The power button switches it off again. To try Sleep again, choose
    it in Settings, Power Button."
  - empty: "The battery was nearly empty, so the GameShell switched itself off while asleep."
- [ ] **Step 4: Run `sync_words.py`, translate into the other nine files, run the whole suite.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(launcher): Sleep in Home, in Power OFF and as the power button's setting`

---

### Task 7: MENU still ends a game after waking

**Files:** Modify `os/games/gsgames/play.py` (`Menu`), `os/versions.env`. Test: `os/tests/test_games_play.py`.

- [ ] **Step 1: Failing tests:** `test_menu_works_after_the_keypad_came_back` (the pipe closes, `keypads()` names nothing for 1.5 s, then
  another one; held there, the game is ended), `test_a_menu_press_from_before_the_sleep_is_forgotten` (down, then gone, then back
  without a release: the game lives), `test_no_keypad_at_the_start_is_looked_for_too`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement:** the loop runs until `over`; without an open keypad it looks once a second; a keypad that goes is closed and
  its press forgotten.
- [ ] **Step 4: Run the file.** Expected: PASS.
- [ ] **Step 5: Commit** `fix(games): find the keypad again after it was away`

---

### Task 8: Guide, licences, and everything together

**Files:** Modify `docs/guide.md` (section "Sleep" after "Speed", and "What differs from 0.5"), `docs/os/licenses.md`,
`os/versions.env`. Create `docs/os/stage-6-sleep-checklist.md`. Test: `test_release.py`.

- [ ] **Step 1: Failing tests:** the guide has "## Sleep"; it says that asleep is not off, that a full 1200 mAh battery is empty in less
  than a day by calculation, that network connections stop, how to shut down, and that the numbers are from one GameShell.
  `licenses.md` names Crust (BSD-3-Clause or GPL-2.0-only) with its commit, and U-Boot (GPL-2.0-or-later) with whose patches.
- [ ] **Step 2: Write them, and the checklist with one line for each step of the design's "Checking it".**
- [ ] **Step 3: Build it all:** `for t in sleep packages image; do bash os/build.sh $t; done; bash os/build.sh test`, and
  `git ls-files | sh os/release/check-public.sh`. Expected: no failure, no unexpected skip.
- [ ] **Step 4: Commit** `docs(sleep): the guide, the licences and the checklist`

---

### Task 9: The round on the owner's GameShell

**Files:** Create `os/probes/sleep_round.py`. Results go into `docs/os/stage-6-sleep-checklist.md` and `stage-6-sleep-decisions.md`.

The packages come through the local package source (`os/build.sh repo`), as a normal update. Each step has to pass before the next.

- [ ] **Step 1: Starts.** Ten each way, timed from the restart to the menu; restart and shut down from the new start. Then look for time
  to win back: the second loader reads the start script straight from the card, without looking for other drives. It stays only if
  ten starts pass again.
- [ ] **Step 2: The way back.** A loader that hangs (its first instruction a jump to itself), a damaged `scp.img`, a missing file. Expected:
  the menu each time without a hand on the power, and the marks as in Task 3.
- [ ] **Step 3: 100 sleeps** with `{"battery": 50, "every": 12, "looks": 100}`. Expected: 100 wakes, the menu's process id the same, no
  watchdog in the journal, `gs-check` good, Wi-Fi back. Then a running game through three looks. Expected: its picture is the same.
- [ ] **Step 4: Games:** RetroArch, SDL (OpenTyrian), 3D (FreeDM), LÖVE, a program of Home. MENU held after waking ends each.
- [ ] **Step 5: Eight hours,** woken by the button. The owner reads the meter with the light on, and once with it off.
- [ ] **Step 6: Failures,** with `{"silent": true}`: once, twice; then the power pulled while asleep. Expected: as the design says.
- [ ] **Step 7: At 1200 MHz,** with the owner there. Expected: asleep at normal speed, 1200 afterwards.
- [ ] **Step 8: The TV and a Bluetooth headset.** What does not come back is written down, and the owner decides.
- [ ] **Step 9: The owner plays,** sleeps in the middle of a game, wakes it, hears the sound and plays on.
- [ ] **Step 10: Commit** `docs(sleep): what the round on a GameShell showed`. Then the review of the whole branch, and merging and pushing
  as the owner says.

## My calls, to check while reading

- **On a TV with a battery in, the picture comes back for a few seconds every 30 minutes** while the battery is looked at. The small
  screen stays dark. Without a battery there are no such looks.
- The button acts when it is let go, not when it goes down. Otherwise letting go would wake it again.
- When it is not clear what woke it, it counts as the button, so it can never go back to sleep on the player.
- Programs are stopped with systemd's own freezing, and systemd's watch over frozen programs is off for that time.
- Holding the button longer than a short press, but less than the 10 seconds that cut the power, also sleeps.
