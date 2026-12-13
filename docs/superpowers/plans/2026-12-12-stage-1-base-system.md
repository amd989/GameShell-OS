# Stage 1: Base System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A GameShell image with safe heat control, the final card layout, a working power button, headphone muting and package updates, plus written answers to the questions that could still change the design.

**Architecture:** Everything lives under `os/`. Docker builds a kernel, U-Boot and a small Python package (`gsbase`) as Debian packages, and an image from them. Device logic is plain Python working on paths passed in, so it is tested in a container without hardware. After one flash, the device takes every later change as a package over SSH, which also proves the update path.

**Tech Stack:** Debian 13 armhf, Linux 6.18.67, U-Boot 2026.07, Python 3 (standard library only on the device), pytest, Docker, mmdebstrap.

**Spec:** `docs/superpowers/specs/2026-12-12-gameshell-os-design.md`, stage 1 under "Order of work".

**Elsewhere:** `Code/Kernel/v0.6/*` and the mainboard schematic are in [clockworkpi/GameShell](https://github.com/clockworkpi/GameShell).
The plan was started in a fork of it and moved here on 2026-12-13.

## Global Constraints

- Nothing under `spike/` is changed; needed files are copied into `os/` with their credits.
- Build needs only Docker, on Windows (Git Bash) or Linux. Containers run with `--platform linux/amd64`.
- Every download is pinned to a version and a checksum in `os/versions.env`.
- No ROMs, BIOS files or passwords in the image. No account has a password set.
- Nothing is copied from `LauncherGoDev`, `launchergo` or `clockworkpi/Menu`.
- User `cpi`, home `/home/cpi`. Games in `/home/cpi/games/<system>`, music in `/home/cpi/music`.
- Card: part 1 FAT 256 MB, part 2 ext4 4 GB, part 3 exFAT for the rest. Minimum card 8 GB.
- Screen clock divider stays at 6. Normal CPU limit stays at 1008 MHz.
- **No emulator runs on the device before Task 3's heat check has passed on it.**
- SSH is off unless a public key file is on part 1.
- No em dashes in any text. Commits follow Conventional Commits.
- Work on branch `feat/os-base`. Nothing is pushed until the owner says it is ready.
- The owner's checks are marked **OWNER**. There are two main sessions, in Tasks 7 and 13. In between, Tasks 10, 11 and 12 need them to swap the card, plug in a TV, pair a Bluetooth device and copy one folder; ask for these together.
- Later stages, not this one: the USB network service and its Gateway page (only the kernel part is built here), RetroArch builds, the launcher, the public repository and the real signing key.

## Review Focus

1. Power cut while a new kernel is being installed: the device still boots, with the old or the new kernel. (Task 4)
2. Power cut during the first boot's card setup: the next boot finishes it, and a games part holding files is never formatted. (Task 5)
3. `wifi.txt` saved by Windows Notepad (BOM, CRLF), or a name or password with `;`, `\`, `#`, spaces at the ends or accents: it connects. (Task 6)
4. Power cut during an update: the next update repairs the package state instead of failing for good. (Task 8)
5. A full games part or a card pulled out earlier without shutdown: the system still boots and says what is wrong. (Task 5)

## File Structure

| Path | Job |
| --- | --- |
| `os/build.sh` | One entry: `test`, `kernel`, `uboot`, `packages`, `image`, `repo`, `all` |
| `os/versions.env` | Versions, addresses, checksums |
| `os/kernel/` | `build.sh`, `config`, `patches/`, `drivers/`, `dts/` |
| `os/uboot/` | `build.sh`, `config`, `patches/`, `boot.cmd` |
| `os/base/gsbase/` | Device Python package: `bootstate`, `card`, `setup`, `update`, `check` |
| `os/base/files/` | Units, logind and apt settings, installed as laid out |
| `os/base/build.sh` | Makes the `gs-base` package |
| `os/image/build.sh` | Root file system and card image |
| `os/repo.sh`, `os/deploy.sh` | Local signed package repository; put it on a device and update |
| `os/probes/` | One script per open question |
| `os/tests/` | pytest, run in a container |
| `docs/os/stage-1-findings.md` | Measured results and decisions |

---

### Task 1: Skeleton, test runner, kernel package

**Files:**
- Create: `os/build.sh`, `os/versions.env`, `os/.gitignore`, `os/.gitattributes`, `os/kernel/**`, `os/tests/test_kernel_package.py`, `os/README.md`

**Interfaces:**
- Produces: `os/build.sh <target>`, output in `os/out/`. Package `gs-kernel-<release>` (release string `6.18.67-gs1`) holding `/usr/lib/modules/<release>/` and `/usr/lib/gs-kernel/<release>/{zImage,lcd.dtb,config}`. Package `gs-kernel` depends on the newest one.
- Versioned package names let two kernels stay installed at once.

- [ ] **Step 1: Commit what exists.** Create branch `feat/os-base` from the current one. Commit `spike/` as `chore: add the Linux 6.18 hardware test` and `docs/` as `docs: add the OS design and stage 1 plan`.
- [ ] **Step 2: Write `os/build.sh` and the test target.** `test` runs `python3 -m pytest -q os/tests` in `debian:trixie` with python3-pytest, fdisk, dosfstools, mtools, exfatprogs, e2fsprogs, apt-utils, gnupg, device-tree-compiler and u-boot-tools. Docker volume `gs-work` keeps sources, as in the spike.
- [ ] **Step 3: Write the failing test** in `os/tests/test_kernel_package.py` (skipped with a clear reason when `os/out/packages` is empty):

```python
WANTED = ["SUN4I_GPADC", "EXFAT_FS", "ZRAM", "INPUT_UINPUT", "USB_CONFIGFS", "USB_CONFIGFS_ECM",
          "USB_CONFIGFS_RNDIS", "DRM_ITE_IT66121", "DRM_DISPLAY_CONNECTOR", "I2C_CHARDEV", "LEDS_TRIGGER_TIMER"]

def test_kernel_options(kernel_config):           # fixture: dict from the packaged config
    missing = [o for o in WANTED if kernel_config.get("CONFIG_" + o) not in ("y", "m")]
    assert missing == []

def test_two_kernels_can_coexist(kernel_deb):     # fixture: path of gs-kernel-<release>
    files = deb_files(kernel_deb)
    assert all(RELEASE in f for f in files if not f.endswith("/"))

def test_dtb_has_thermal_zone(kernel_deb):
    assert "cpu-thermal" in dtc_text(kernel_deb, "lcd.dtb")
```

- [ ] **Step 4: Run** `os/build.sh test`. Expected: skipped (nothing built).
- [ ] **Step 5: Copy the spike's drivers, patch, DTS and config into `os/kernel/`,** add the options above plus `CONFIG_LOCALVERSION="-gs1"` and `CONFIG_ZSTD_COMPRESS=y` with `CONFIG_ZRAM_DEF_COMP_ZSTD=y`. Keep the spike's "NOT SET" check and make it fail the build. Package with `dpkg-deb --root-owner-group`.
- [ ] **Step 6: Run** `os/build.sh kernel && os/build.sh test`. Expected: 3 passed.
- [ ] **Step 7: Commit** `feat(kernel): package Linux 6.18 with heat sensor, exFAT and HDMI support`

### Task 2: U-Boot with a way back to the previous kernel

**Files:**
- Create: `os/uboot/{build.sh,config,boot.cmd,patches/}`, `os/tests/test_boot_script.py`

**Interfaces:**
- Produces: `os/out/uboot/u-boot-sunxi-with-spl.bin`, `os/out/uboot/boot.scr`, and a `sandbox` U-Boot in the `gs-work` volume for tests.
- Part 1 layout, used by Tasks 4, 5 and 7:

| File | Meaning |
| --- | --- |
| `kernel/new/`, `kernel/prev/` | each `zImage`, `lcd.dtb`, `release` |
| `gs.txt` | `kernel=new\|prev`, `dclk=6`, `extra=` |
| `try1`, `try2` | written by U-Boot before starting; removed by the system once it is up |

- Choice made by `boot.cmd`: use `prev` when `gs.txt` says so, when `try2` exists, or when `kernel/new/zImage` is missing; but only if `kernel/prev/zImage` exists. Otherwise `new`. Before starting `new`: write `try2` if `try1` exists, else `try1`. Never write them for `prev`.
- It prints `gs: kernel=<new|prev>` right before loading, and passes `gs.kernel=<new|prev>` on the kernel command line with the spike's arguments. It uses `${devtype} ${devnum}:1`, defaulting to `mmc 0`.
- After `bootz` comes `reset`: U-Boot hands a broken kernel file back, and without it the device would sit there dark.

- [ ] **Step 1: Write the failing tests.** Each builds a FAT image with mtools, runs the script in sandbox U-Boot with `devtype=host`, and reads the output and the image afterwards.

```python
@pytest.mark.parametrize("files, gs, expect, left", [
    ({"new", "prev"}, "",                   "new",  {"try1"}),
    ({"new", "prev", "try1"}, "",           "new",  {"try1", "try2"}),
    ({"new", "prev", "try1", "try2"}, "",   "prev", {"try1", "try2"}),
    ({"prev"}, "",                          "prev", set()),
    ({"new", "prev"}, "kernel=prev\r\n",    "prev", set()),
    ({"new", "try1", "try2"}, "",           "new",  {"try1", "try2"}),   # nothing to go back to
])
def test_kernel_choice(files, gs, expect, left): ...   # asserts f"gs: kernel={expect}" and the try files
def test_extra_and_dclk_reach_the_command_line(): ...  # gs.txt "dclk=12\r\nextra=foo=1 bar\r\n"
```

- [ ] **Step 2: Run** `os/build.sh test`. Expected: FAIL, no `boot.cmd`.
- [ ] **Step 3: Write `boot.cmd` and `build.sh`** from the spike's U-Boot files; build the sandbox once per version. Sandbox cannot start an ARM kernel; the tests only look at what the script printed and wrote before that.
- [ ] **Step 4: Run** `os/build.sh uboot && os/build.sh test`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(uboot): fall back to the previous kernel after two failed starts`

### Task 3: Device self-check and heat control proof

**Files:**
- Create: `os/base/gsbase/{__init__,check}.py`, `os/base/files/usr/sbin/gs-check`, `os/probes/heat.py`, `os/tests/test_check.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class Result:
    name: str
    status: str      # "ok" | "bad" | "info"
    detail: str

def run_all(root: Path = Path("/")) -> list[Result]
```

- `gs-check` prints one line per result, `--json` a list; exit code 1 when anything is `bad`.
- Checks: `temperature` (zone `cpu-thermal`, ok from 10 to 95 °C), `cooling` (a CPU cooling device is bound), `cpu_max` (1008000), `screen` (connector connected, 320x240), `keypad` (USB id 4242:e131), `backlight`, `sound`, `3d`, `wifi`, `bluetooth`, `battery` (info; "not detected" when `present` is 0), `games_part` (mounted, writable, over 100 MB free), `kernel` (`new` or `prev`), `failed_units`, `memory` (info).

- [ ] **Step 1: Write the failing tests** against a fake `/sys` and `/proc` tree under `tmp_path`:

```python
def test_missing_heat_sensor_is_bad(root):
    assert status(root, "temperature") == "bad"
def test_temperature_in_range(root):
    zone(root, "cpu-thermal", 48200); assert get(root, "temperature") == Result("temperature", "ok", "48 °C")
def test_too_hot_is_bad(root):
    zone(root, "cpu-thermal", 97000); assert status(root, "temperature") == "bad"
def test_no_battery_is_information_not_failure(root): ...   # present=0 -> ("info", "not detected")
def test_unreadable_file_does_not_stop_the_others(root): ... # every check name is still in the list
```

- [ ] **Step 2: Run, see them fail, implement, run again.** Expected: all pass.
- [ ] **Step 3: Write `os/probes/heat.py`:** loads all four cores for 600 s, logs temperature and CPU speed every 5 s as CSV, stops by itself at 100 °C. It prints `PASS` when the temperature never went above 95 °C and, if it reached 75 °C, the speed dropped below 1008 MHz afterwards. When 75 °C is never reached, it sets the CPU cooling device to its highest state for 5 s and passes if the speed drops.
- [ ] **Step 4: Commit** `feat(base): add a device self-check and a heat test`

Run on the device in Task 7, before anything heavier.

### Task 4: Installing kernels safely

**Files:**
- Create: `os/base/gsbase/bootstate.py`, `os/base/files/usr/sbin/gs-kernel-install`, `os/base/files/usr/lib/systemd/system/gs-boot-ok.service`, `os/tests/test_bootstate.py`
- Modify: `os/kernel/build.sh` (package script calls `gs-kernel-install <release>` after installing)

**Interfaces:**
- Consumes: part 1 layout from Task 2.
- Produces:

```python
def read_settings(boot: Path) -> dict[str, str]
def write_settings(boot: Path, **changes: str) -> None      # keeps unknown lines; CRLF in, CRLF out
def install_kernel(boot: Path, source: Path, release: str) -> None
def mark_ok(boot: Path, cmdline: str) -> str                # returns "new" or "prev"
```

- `install_kernel`: copy into `kernel/incoming/`, sync, remove `prev`, rename `new` to `prev`, rename `incoming` to `new`, sync, remove `try1`/`try2`, set `kernel=new`. Reinstalling the release that is already `new` replaces it and leaves `prev` alone.
- `mark_ok`: remove the try files. If the command line says `gs.kernel=prev` while `gs.txt` says `new`, set `kernel=prev`, so a broken kernel is not tried again until a newer one is installed.
- `gs-boot-ok.service` runs it 20 s after `multi-user.target`.

- [ ] **Step 1: Write the failing tests**

```python
def test_install_keeps_the_old_kernel(boot): ...       # new=B, prev=A after installing B over A
def test_same_release_twice_keeps_prev(boot): ...      # prev is still A
def test_failed_new_kernel_is_not_tried_again(boot):
    mark_ok(boot, "gs.kernel=prev"); assert read_settings(boot)["kernel"] == "prev"
def test_next_install_tries_new_again(boot): ...       # kernel == "new", no try files

@pytest.mark.parametrize("cut", range(12))
def test_power_cut_at_any_step_leaves_a_bootable_card(boot, cut, monkeypatch):
    # every file operation goes through gsbase.bootstate.fs; the cut-th one raises PowerCut
    with suppress(PowerCut): install_kernel(boot, SOURCE_B, "B")
    assert complete(boot / "kernel/new") or complete(boot / "kernel/prev")
    install_kernel(boot, SOURCE_B, "B")                # and a retry completes it
    assert (boot / "kernel/new/release").read_text() == "B"
```

- [ ] **Step 2: Run, see them fail, implement, run again.** Expected: all pass.
- [ ] **Step 3: Commit** `feat(base): install kernels without risking a dead device`

### Task 5: The games part

**Files:**
- Create: `os/base/gsbase/card.py`, `os/base/files/usr/lib/systemd/system/gs-card.service`, `os/base/files/usr/sbin/gs-card`, `os/tests/test_card.py`

**Interfaces:**
- Produces:

```python
def next_step(parts: list[Part], disk_bytes: int, part3_fs: str | None, pending: bool) -> str
    # "create" | "format" | "mount" | "too_small"
def part3_geometry(disk_bytes: int, part2_end: int) -> tuple[int, int]   # start, size; both multiples of 1 MiB
def prepare_folders(data: Path) -> None
```

- The image has parts 1 and 2 only. First boot creates part 3 with `sfdisk --append --no-reread` and `partx`, formats it exFAT with label `GAMES`, and mounts it at `/data` (uid and gid `cpi`, umask 022). exFAT cannot be grown, so it is created at full size once.
- Marker `card-setup` on part 1 is written before creating and removed after formatting. **Format only if the marker exists and `blkid` finds no file system.** A part 3 with any file system is never formatted.
- `prepare_folders` makes `games/`, `music/`, `saves/` and one folder in `games/` and `saves/` per system, named as `ROM=` in 0.5's `action.config` files (checked): `MAME NESTOPIA SFC9X PocketSNES MGBA PicoDrive GGEAR COLECO LYNX mupen64 Fuse UAE PCSX`. 0.5's three Game Boy entries share `MGBA`. `/home/cpi/games` and `/home/cpi/music` are links to `/data/games` and `/data/music`.
- Every boot: `fsck.exfat -p` before mounting. If the part is missing, damaged or full the boot goes on, and the reason is written to `/run/gs-card.txt` and shown by `gs-check`.

- [ ] **Step 1: Write the failing tests**

```python
def test_new_card_creates(): ...                        # two parts, 8 GB -> "create"
def test_interrupted_before_format(): ...               # part 3, no fs, marker -> "format"
def test_never_formats_without_marker():
    assert next_step(THREE, GB8, None, pending=False) == "mount"
def test_never_formats_an_existing_file_system():
    assert next_step(THREE, GB8, "exfat", pending=True) == "mount"
def test_four_gb_card_is_too_small(): ...               # "too_small"
def test_geometry_is_aligned_and_fits(): ...            # for 7.4, 14.8, 59.5 and 476 GB cards
def test_real_partition_table(tmp_path): ...            # sparse 8 GB file, real sfdisk: part 3 appears, 1 and 2 unchanged
def test_full_or_damaged_part_does_not_stop_boot(): ... # mount command fails -> reason file written, exit code 0
```

- [ ] **Step 2: Run, see them fail, implement, run again.** Expected: all pass.
- [ ] **Step 3: Commit** `feat(base): create the games part on first boot`

### Task 6: Wi-Fi and SSH from the card, power button

**Files:**
- Create: `os/base/gsbase/setup.py`, `os/base/files/usr/sbin/gs-setup`, `os/base/files/usr/lib/systemd/system/gs-setup.service`, `os/base/files/etc/systemd/logind.conf.d/gameshell.conf`, `os/base/files/etc/systemd/system.conf.d/gameshell.conf`, `os/base/build.sh`, `os/tests/test_setup.py`

**Interfaces:**
- Consumes: `gsbase.card`, `gsbase.bootstate`, `gsbase.check`.
- Produces: package `gs-base` with everything in `os/base/`.

```python
def parse_wifi(raw: bytes) -> dict[str, str]           # ssid, psk, country
def nm_profile(wifi: dict[str, str]) -> str            # NetworkManager keyfile text
def install_ssh_key(raw: bytes, home: Path) -> bool    # False when no line is a valid public key
```

- Same files as in the spike: `wifi.txt`, `ssh-key.txt`. SSH starts only when a valid key was installed. After a Wi-Fi profile was made, `wifi.txt` is kept, and the guide says its password is readable on the card.
- Power button: `HandlePowerKey=poweroff`, `HandlePowerKeyLongPress=ignore`. `DefaultTimeoutStopSec=8s`, so a running program gets eight seconds to save.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("raw, ssid, psk", [
    (b"ssid=Home\npsk=secret123\n", "Home", "secret123"),
    (b"\xef\xbb\xbfssid=Home\r\npsk=secret123\r\n", "Home", "secret123"),       # Notepad
    (b"ssid=Caf\xc3\xa9 2\npsk= lead and trail \n", "Café 2", " lead and trail "),
    (b"ssid=a;b\\c#d\npsk=x;y\\z#=1\n", "a;b\\c#d", "x;y\\z#=1"),
])
def test_wifi_round_trip(raw, ssid, psk): ...           # read nm_profile back with GLib.KeyFile and compare
def test_open_network_has_no_security_section(): ...    # no psk line
def test_utf16_file_from_notepad(): ...                 # UTF-16 LE with BOM parses too
def test_private_key_is_refused(tmp_path): ...          # "-----BEGIN OPENSSH PRIVATE KEY-----" -> False, nothing written
def test_authorized_keys_mode(tmp_path): ...            # 0600 in a 0700 folder
```

- [ ] **Step 2: Run, see them fail, implement, run again.** GLib reads the profile in the test because NetworkManager uses it too; add `python3-gi` to the test container. Expected: all pass.
- [ ] **Step 3: Commit** `feat(base): set up Wi-Fi and SSH from the card and shut down on the power button`

### Task 7: The image, and the first session with the owner

**Files:**
- Create: `os/image/build.sh`, `os/image/README-CARD.txt`, `os/tests/test_image.py`, `docs/os/stage-1-findings.md`

**Interfaces:**
- Consumes: all packages so far.
- Produces: `os/out/gameshell-os.img.xz` with a `.sha256`.

- [ ] **Step 1: Write the failing tests** on the built image (skipped when there is none), reading it with sfdisk, mtools and debugfs:

```python
def test_parts(): ...              # exactly two: 256 MB type c, 4096 MB type 83; U-Boot signature at 8 KiB
def test_no_password_anywhere(): ...   # every /etc/shadow password field is "*", "!" or "!*"
def test_no_host_keys_shipped(): ...
def test_ssh_is_off_by_default(): ...
def test_root_is_at_most_70_percent_full(): ...
def test_wifi_settings_for_both_modules(): ...   # 43430a0 and 43430 files named for this board
def test_wifi_rules_use_upstream_signature(): ...
def test_no_roms_or_bios(): ...    # no file with a checksum listed in os/tests/forbidden.sha1 or a console ROM extension
```

- [ ] **Step 2: Build it** from the spike's image script, changed to: install our packages with apt from a local repository, user `cpi` (groups `sudo audio video render input netdev`, sudo without password as no password exists), zram swap of 512 MB, the layout above. Keep the spike's `gs-test` menu as the program on screen; it goes away in stage 3.
- [ ] **Step 3: Run** `os/build.sh all && os/build.sh test`. Expected: all pass.
- [ ] **Step 4: Commit** `feat(image): build the stage 1 image`
- [ ] **Step 5: OWNER, session 1.** Send the image with this list: put `wifi.txt` and `ssh-key.txt` on the card; boot; wait for the menu; press the power button once and see it shut down; press again and see it boot; put the card in the PC and open the games part in Windows.
- [ ] **Step 6: Over SSH:** run `gs-check` (nothing `bad`), then `heat.py`. **Stop here if it does not print `PASS`:** nothing later runs on the device until it does. Write temperatures, boot time (`systemd-analyze`) and memory into the findings.
- [ ] **Step 7: Over SSH, test the way back:** replace `kernel/new/zImage` with 1 MB of zeros, restart, expect `gs-check` to say `kernel: prev` after at most three starts. Reinstall the kernel, expect `new`.
- [ ] **Step 8: Commit** `docs: record the first run of the stage 1 image`

### Task 8: Updates from a signed repository

**Files:**
- Create: `os/repo.sh`, `os/deploy.sh`, `os/base/gsbase/update.py`, `os/base/files/usr/sbin/gs-update`, `os/tests/test_update.py`

**Interfaces:**
- Produces:

```python
def check(run=subprocess.run) -> list[tuple[str, str, str]]     # package, installed, available
def install(run=subprocess.run) -> int                          # exit code; repairs first
```

- `os/repo.sh` makes `os/out/repo/` with `apt-ftparchive`, suite `testing`, signed with a key made in the `gs-work` volume. **This is a throwaway test key;** the owner's real one is made in stage 5.
- `os/deploy.sh <address>` copies the repository to `/var/lib/gs-repo` over SSH and runs `gs-update install`. The device reads it through a `file:` source with `Signed-By`, so no port is opened on the PC.
- `install` runs, in order: `dpkg --configure -a`, `apt-get -f install`, `apt-get update`, `apt-get full-upgrade`, all without questions and keeping changed settings files.

- [ ] **Step 1: Write the failing tests** in a container with a small root and fake packages:

```python
def test_upgrade_installs_the_newer_version(): ...
def test_unsigned_or_altered_repository_is_refused(): ...     # one byte changed in Packages -> nothing installed, exit code not 0
def test_interrupted_update_is_repaired(): ...                # package left half-configured -> next install() ends clean
def test_offline_gives_a_clear_message(): ...                 # "No connection", exit code 2, installed packages untouched
```

- [ ] **Step 2: Run, see them fail, implement, run again.** Expected: all pass.
- [ ] **Step 3: On the device:** release `gs2` of the kernel and a new `gs-base`, run `os/deploy.sh <address>`, restart. Expected: `uname -r` ends in `-gs2`, `gs1` is in `kernel/prev`, `gs-check` has nothing `bad`.
- [ ] **Step 4: Commit** `feat(update): update the device from a signed package repository`

### Task 9: Headphones mute the speaker

**Files:**
- Create: `os/kernel/patches/0002-sun8i-codec-analog-jack.patch`, `os/probes/jack.py`
- Modify: `os/kernel/dts/sun8i-r16-clockworkpi-cpi3.dts`

**Interfaces:**
- Produces: sound card jack `Headphone` (an input device reporting `SW_HEADPHONE_INSERT`), which stage 3 uses for its icon.

Facts that shape this:
- The schematic routes the detect line to the amplifier only through resistors marked "not fitted", so hardware does not mute it.
- Mainline detects headphones only on the A64. The A33 has the same circuit in another place: control at `+0x8`, data at `+0xc`, enable at `+0x4` from the analog codec's register, interrupt `GIC_SPI 46`. `Code/Kernel/v0.6/515_sound.patch` has working values (threshold 1 for insertion, microphone bias on at start).
- `simple-card` already offers jacks to helper components through `get_jack_type` and `set_jack`, and the A33's analog codec is such a helper.

- [ ] **Step 1: Write `jack.py`:** plays a quiet tone and prints each change of `SW_HEADPHONE_INSERT` and of the amplifier pin PL3. Run it on the device. Expected now: no jack device.
- [ ] **Step 2: Write the patch:** map the larger register range (device tree `reg` size `0x10`), request the interrupt, debounce 200 ms, implement the two hooks in the analog codec, and report the jack. Let the sound system switch the amplifier with an inverted jack pin named `Speaker`; add the `Speaker` widget and route in the device tree. Do not toggle the GPIO directly.
- [ ] **Step 3: Build, deploy as `gs3`.** Expected from `dmesg`: no sound errors. From `gs-check`: `sound` ok.
- [ ] **Step 4: Commit** `feat(kernel): mute the speaker while headphones are plugged in`

The owner confirms it by ear in Task 13.

### Task 10: How fast 0.5 is

**Files:**
- Create: `os/probes/baseline-0.5.md`
- Modify: `docs/os/stage-1-findings.md`

- [ ] **Step 1: Write the instructions:** put the 0.5 card in; time from pressing power to the menu with a phone, three times; add this PC's SSH key with one command the owner runs (it asks for the card's password, which only the owner types); for each system the owner has a game for, turn on RetroArch's frame counter and note the number after one minute.
- [ ] **Step 2: Over SSH, read only:** memory in use at the menu, `systemd-analyze`, CPU speed setting, `retroarch.cfg`, and the keys each standalone emulator uses. The host key must match the one this PC already remembers for that card; stop if it does not.
- [ ] **Step 3: Fill the table** (system, game, 0.5 frame rate, menu time, memory) and commit `docs: record the 0.5 baseline`

### Task 11: HDMI

**Files:**
- Create: `os/kernel/dts/sun8i-r16-clockworkpi-cpi3-hdmi.dts`, `os/kernel/patches/0003-hdmi-bridge.patch`, `os/probes/hdmi.sh`
- Modify: `os/uboot/boot.cmd`, `os/tests/test_boot_script.py`, `os/kernel/build.sh` (adds `hdmi.dtb` next to `lcd.dtb`)

Wiring, from the schematic's last page and ClockworkPi's 5.15 tree: IT66121 at address `0x4c` on `i2c0` (PH2, PH3), fed by ELDO1 at 3.3 V, 18-bit picture on the same PD pins as the screen, sound on AIF2 (PB4, PB5, PB6), cable detect on PL11.

Mainline 6.18 has both drivers but they do not fit together here. The patch does three things:
- `it66121_probe` demands a reset GPIO; the board ties that pin to the system reset. Make it optional.
- `it66121_bridge_attach` refuses to attach unless the caller makes the connector itself; `sun4i_rgb_init` attaches with flags 0. For bridges, pass `DRM_BRIDGE_ATTACH_NO_CONNECTOR` and create the connector with `drm_bridge_connector_init`. The panel path stays as it is.
- `SND_SOC_HDMI_CODEC` has no menu entry of its own; have `DRM_ITE_IT66121` select it when sound is on.
The device tree needs an `hdmi-connector` node after the bridge.

- [ ] **Step 1: On the device with the screen still in use,** after enabling `i2c0` and ELDO1 in the screen's device tree: `i2cdetect -y 0` shows `4c`; PL11 reads 1 with a cable to a switched-on TV and 0 without. Record both. If `4c` is missing, write the finding, tell the owner and skip to Step 5.
- [ ] **Step 2: Extend the boot script tests:** `gs.txt` `video=auto|lcd|hdmi`, default `auto`; `auto` takes `hdmi.dtb` when PL11 is 1; `lcd.dtb` whenever `hdmi.dtb` is missing. In sandbox a variable stands in for the pin.
- [ ] **Step 3: Write the patch and the HDMI device tree** (screen panel and backlight off, bridge on, sound link to `<&codec 1>`). Deploy with the screen tree first and check that the screen still works. Then test with `modetest` at 1280x720 and 640x480, then a tone.
- [ ] **Step 4: Record** which sizes work, how the picture looks, and whether sound plays.
- [ ] **Step 5: Commit** `feat(kernel): HDMI output` or, if it failed, `docs: record the HDMI findings`

### Task 12: The other open questions

**Files:**
- Create: `os/probes/{sleep.sh,bluetooth.sh,pygame_screen.py,retroarch.sh,planet_busters.sh,browser.sh}`
- Modify: `docs/os/stage-1-findings.md`

Each probe installs what it needs on the device only, prints its numbers, and cleans up. Each ends as one table row: question, result, numbers, decision. These are experiments, not features: no tests, and none of it goes into the image.

- [ ] **Step 1: Drawing without a desktop.** `pygame_screen.py` runs as `cpi` from a service on tty1, moves a full-screen picture for 60 s, then starts and waits for a second program that also takes the screen, then draws again. Pass: at least 55 frames a second, keypad works, both hand-overs work, under 60 MB of memory.
- [ ] **Step 2: RetroArch.** Debian's package on the bare screen (`video_context_driver = "kms"`), its menu and then one freely shared homebrew Game Boy game (write down its license). Pass: 59 frames a second or more, sound without gaps for five minutes, temperature below 85 °C. If Debian's build cannot draw without a desktop, note the missing options for our own build in stage 2.
- [ ] **Step 3: Sleep.** `rtcwake -m freeze -s 20` ten times in a row, then sleep and wake with the power button. Pass: picture, keypad, sound and Wi-Fi are back within 10 s every time. Note which one fails if any.
- [ ] **Step 4: Bluetooth.** Scan, pair the owner's headphones or a controller, play music for five minutes with PipeWire and with bluez-alsa. Record gaps and CPU use. Decision: which of the two the system uses; it must also handle speaker, headphones and HDMI.
- [ ] **Step 5: Planet-Busters.** The owner copies the folder from their 0.5 card into `/data`. Run it in `cage` with Xwayland and Debian's SDL 1.2. Pass: starts, takes keys, quits back.
- [ ] **Step 6: A browser for GSPLauncher.** `cog` (WPE WebKit) drawing straight to the screen, with one game from `pleft/GSP` (MIT). Pass: playable, under 400 MB of memory. Try `cage` with Chromium only if `cog` fails.
- [ ] **Step 7: Commit** `docs: answer the open questions of stage 1`

### Task 13: Stage 1 image and the owner's checklist

**Files:**
- Create: `docs/os/stage-1-checklist.md`
- Modify: `os/README.md`, `docs/os/stage-1-findings.md`, the spec (only where a finding changes it, with a note)

- [ ] **Step 1: Build from nothing:** remove `os/out` and the kernel and U-Boot folders in `gs-work`, run `os/build.sh all && os/build.sh test`. Expected: all pass.
- [ ] **Step 2: Write the checklist** with yes/no lines: picture steady; every button; speaker; speaker silent with headphones in and back when out; HDMI picture and sound; power button off and on; games part opens in Windows and a copied file is there on the device; Wi-Fi after a restart; pulling the USB power without shutdown, three times, still boots.
- [ ] **Step 3: OWNER, session 2.** Send the image and the checklist.
- [ ] **Step 4: For every finding that cannot meet the design** (HDMI, sleep, Planet-Busters, GSPLauncher), ask the owner what to do and record the answer in the spec.
- [ ] **Step 5: Commit** `docs: finish stage 1`
