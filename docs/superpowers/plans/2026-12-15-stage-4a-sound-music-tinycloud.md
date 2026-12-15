# Stage 4a: Sound Everywhere, Music Player, TinyCloud Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** approved by the owner on 2026-12-15 ("Yes, build it here"). Built inline, with one independent review at the end. The owner left every choice in it to the builder ("dive in with your picks", 2026-12-15); those are marked **Call**.

**Goal:** Sound plays wherever the player wants it (speaker, wired headphones, a Bluetooth headset, a TV over HDMI) and moves there by itself; the Music Player and TinyCloud of 0.5 come back.

**Architecture:** One sound server, PipeWire with WirePlumber, runs as user `cpi` from boot (lingering), and every program reaches it through ALSA's `default`. It moves playing sound to a Bluetooth headset when one connects and back when it goes. HDMI sound is the kernel's job: in `hdmi.dtb` the sound chip's second port carries a copy of the same stream to the HDMI chip. The Music Player is MPD, also as `cpi`, with pages in the launcher; TinyCloud is one switch in the helper that starts SSH passwords, Samba and AirPlay with a key of this device.

**Tech Stack:** Debian 13 armhf: `pipewire`, `wireplumber`, `pipewire-alsa`, `libspa-0.2-bluetooth`, `mpd`, `python3-mpd` (or our own few lines of the MPD protocol, see Task 5), `samba`, `shairport-sync`; the launcher and helper of stage 3; kernel 6.18 with our patches.

**Spec:** `docs/superpowers/specs/2026-12-12-gameshell-os-design.md`: "Order of work" 4 (Music, TinyCloud, HDMI finished), "Hardware" (Bluetooth, HDMI with sound), "Remote access", and the Music Player and TinyCloud lines of part 1. Stage 4b (Indie Games, Utils, Warehouse, the rest of Home) gets its own plan.

**Also read:** `docs/os/classic-apps.md` (how 0.5's Music Player, TinyCloud and Warehouse look and behave, with every number; this plan does not repeat it), `docs/os/classic-launcher.md`, `docs/os/stage-1-findings.md` (Bluetooth sound, cuts, HDMI), `docs/os/stage-3-findings.md`, `docs/os/stage-3-decisions.md`.

## Global Constraints

- Work in `X:\src\GameShell-OS` on branch `feat/sound` from `main`. Nothing is pushed until the owner says so. Conventional Commits, signed; if 1Password is locked, ask the owner, never bypass it.
- No em dashes in any text. What the owner or a player reads is plain language.
- Tests first. Pictures of new pages are approved by looking at them (`touch os/out/pictures/.new`, run, look, copy, remove `.new`), and the full suite runs with `.new` absent before every commit.
- The limits of stage 3 still hold, measured on the device: menu within 12 s of the kernel's start, 50 ms from button to picture in lists, 90 MB for launcher and helper, back in the menu 1 s after a game. New: games run at the speed of stage 3 (`os/probes/speed.sh`, within 2 %), and sound reaches the speaker within 60 ms of a game writing it.
- Nothing may stop the games: if PipeWire or MPD is missing, broken or slow, games still start and play, with sound straight to the chip. A setting may never leave the sound chip without an output (stage 3's lesson, `test_a_playing_sound_never_loses_every_output`).
- Ask the owner to test only what nobody has seen on this device, and only what needs ears, eyes or a TV.
- Downloads: Debian packages only. No firmware or patch file is shipped without a license (the Bluetooth `.hcd` stays the owner's own copy).

## Review Focus

1. A Bluetooth headset that switches off, walks out of range or runs flat while a game plays: the sound comes back on the speaker within 3 s, the game does not stop or stutter longer than that. (Task 3)
2. PipeWire that crashes, hangs or has not started yet when a game starts (the first seconds after power-on): the game starts and has sound from the chip. (Task 1)
3. A music library with thousands of files, odd names, files that are not music, a missing GAMES part, or MPD still reading it: the Music Player opens at once and says what is going on. (Task 5)
4. TinyCloud switched on and off again, or the GameShell switched off while it is on: after the next start nothing is open that the page says is closed, and the key still works where it says it does. (Task 6)
5. Volume keys while the sound goes somewhere else: they change the loudness of where it is going now, never jump, and the title bar shows that output's level. (Task 2)

## Decisions

1. **PipeWire for everything (Call, as stage 1 proposed).** It can move a stream that is already playing, which bluez-alsa cannot. All programs keep opening ALSA's `default`; only `/etc/asound.conf` changes, as stage 2 planned.
2. **The built-in chip is one plain output in PipeWire**, opened as `hw:0,0` without ALSA's card profiles (`api.alsa.use-acp = false`). Speaker, headphones and "Wired headphones only" stay the kernel's and the helper's business, as now.
3. **New outputs win (Call).** A Bluetooth headset that connects becomes the output at once, also in the middle of a game; when it goes, sound returns to the chip. The Sound page shows where sound goes and lets the player choose by hand.
4. **Volume keys act on the output in use.** On the chip: the nine hardware steps of 0.5 as now. On Bluetooth: the headset's own volume, in the same nine steps. Each output keeps its own level.
5. **HDMI sound** comes with the HDMI picture (`video=hdmi` or a TV at start): the same stream goes to the TV and the speaker stays quiet. Needs kernel gs14 and the owner's TV.
6. **The launcher on HDMI** is drawn three times larger (960x720) in the middle of a 1280x720 picture. Games keep RetroArch's own scaling.
7. **Bluetooth cuts:** the three candidates of stage 1 (no Wi-Fi scans while sound plays, the Wi-Fi coexistence lines, the owner's patch file) are measured in turns with `bluetooth_link.py`; what helps is kept, what does not is written down. Wi-Fi power saving stays off while Bluetooth sound plays.
8. **Music Player as on 0.5:** MPD plays `/data/music` (the `music` folder on the GAMES drive), library, playlist and the spectrum page look like 0.5's (`classic-apps.md`). Music goes on while the player browses the menu and while a game runs, as on 0.5 (`classic-apps.md` 1.7); PipeWire mixes both. 0.5 stopped the music when the Play List was left with B; that goes against the design ("playback continues while browsing menus"), so here only Y and the playlist's own keys stop it.
9. **The spectrum is computed in the launcher**, from MPD's FIFO output, without numpy: a few bands with Goertzel filters, at most 20 pictures a second, only while the page is shown.
10. **TinyCloud has one switch, off on a new card (spec, Call).** On: a key of this device is made once (three short words from a fixed list, kept in `/var/lib/gameshell/tinycloud-key`, readable by root only), it becomes `cpi`'s password for SSH and for Windows sharing, and SSH, Samba (shares `games` and `music`, read and write, user `cpi`) and AirPlay start. Off: all three stop, password logins are refused again. SSH with a key file (`ssh-key.txt`) works whatever the switch says. "New key" on the page makes another one.
11. **AirPlay** is shairport-sync into PipeWire, so it plays wherever the rest plays; its name is the GameShell's host name, as on 0.5.
12. **USB network address** is shown on the TinyCloud page as on 0.5 (192.168.10.1, from stage 3).

## Limits to keep

| What | Limit | Why |
| --- | --- | --- |
| Menu after the kernel starts | 12 s | as stage 3 |
| Sound delay, game to speaker | 60 ms | games feel wrong beyond that |
| Game speed with PipeWire | within 2 % of stage 3 | |
| Processor at the menu, nothing playing | PipeWire, WirePlumber and MPD together below 1 % of one core | they run all the time |
| Memory of PipeWire, WirePlumber and MPD | 40 MB together | games need the rest |
| Back on the speaker after a headset is gone | 3 s | |
| Music Player opens | 0.5 s, also with 5,000 files | |

## File Structure

| Path | Job |
| --- | --- |
| `os/base/files/etc/asound.conf` (owned by gs-games today) | `default` goes to PipeWire |
| `os/launcher/files/usr/share/gameshell/pipewire/` | PipeWire and WirePlumber settings of ours: plain chip output, no seat monitoring, priorities |
| `os/launcher/files/usr/lib/systemd/user/` drop-ins | PipeWire, WirePlumber and MPD as `cpi`, restarted when they stop |
| `os/launcher/gshelper/sound.py` | outputs, the one in use, its volume, choosing one; talks to PipeWire with `wpctl`/`pw-dump` as `cpi` |
| `os/launcher/gshelper/volume.py` | the volume keys act on the output in use |
| `os/games/gsgames/play.py` | `_environment()`: PipeWire's socket, or straight to the chip when it is not there |
| `os/kernel/dts/sun8i-r16-clockworkpi-cpi3-hdmi.dts`, `os/kernel/patches/0008-sun8i-codec-aif2-copy.patch` | HDMI sound (gs14) |
| `os/launcher/gslauncher/display.py` | HDMI: the picture three times larger |
| `os/launcher/gslauncher/pages/music*.py`, `gslauncher/mpd.py` | Music Player |
| `os/launcher/gshelper/tinycloud.py`, `gslauncher/pages/tinycloud.py` | TinyCloud |
| `os/tests/test_sound_server.py`, `test_helper_sound.py`, `test_launcher_music.py`, `test_mpd.py`, `test_helper_tinycloud.py`, `test_launcher_tinycloud.py`, `test_hdmi_sound.py` | tests |

---

### Task 1: One sound server

**Files:** Create `os/launcher/files/usr/share/gameshell/pipewire/{pipewire.conf.d/gameshell.conf,wireplumber.conf.d/gameshell.conf}`, `os/launcher/files/usr/lib/systemd/user/{pipewire,wireplumber}.service.d/gameshell.conf`, `os/tests/test_sound_server.py`. Modify `os/games/files/etc/asound.conf` (or move it to gs-base if that owns sound now), `os/games/gsgames/play.py` (`_environment`), `os/games/files/usr/share/gameshell/retroarch.cfg` and `settings.run_config` (audio device), `os/launcher/build.sh` (Depends), `os/launcher/postinst` (`loginctl enable-linger cpi`, settings links), `os/image/build.sh`.

**Interfaces, produces:** `play.sound_env(runtime: Path = Path("/run/user/1000")) -> dict[str, str]`: `PIPEWIRE_RUNTIME_DIR` when `pipewire-0` is there and answers, else `AUDIODEV=plughw:0,0` and RetroArch's `audio_device = "plughw:0,0"` in `run.cfg`.

- [ ] **Step 1: Write the failing tests**

```python
def test_default_goes_to_pipewire(): ...                       # asound.conf: pcm.!default type pipewire, ctl too
def test_the_chip_is_one_plain_output(): ...                   # use-acp false, hw:0,0, 44100 first in allowed rates
def test_bluetooth_without_a_desktop(): ...                    # monitor.bluez.seat-monitoring = disabled
def test_pipewire_starts_again_when_it_stops(): ...            # Restart=always, RestartSec=1 in the drop-ins
def test_games_go_straight_to_the_chip_without_pipewire(tmp_path): ...    # no socket: AUDIODEV=plughw:0,0, run.cfg audio_device
def test_games_find_pipewire_without_a_login(tmp_path): ...    # socket there: PIPEWIRE_RUNTIME_DIR, whatever XDG_RUNTIME_DIR the launcher has
def test_a_socket_that_does_not_answer_counts_as_none(tmp_path): ...      # connect() refused or 0.2 s without answer
```

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS).
- [ ] **Step 3: On the device:** menu time three starts (limit 12 s); `speed.sh` with games A and C (within 2 %); sound delay with `os/probes/jack.py` or a loopback of the headphone jack if that cannot (limit 60 ms; if over, lower PipeWire's quantum to 256 and measure again); `kill -9` of PipeWire in the middle of a game: the game goes on, sound back within 2 s; PipeWire masked: games start with sound from the chip; processor and memory at the menu (limits). Stage 2's 14 systems start, sound judged by `aplay`'s position moving, not by frames.
- [ ] **Step 4: Commit** `feat: one sound server for all programs`

### Task 2: Outputs and volume

**Files:** Create `os/launcher/gshelper/sound.py`, `os/tests/test_helper_sound.py`. Modify `gshelper/volume.py`, `gshelper/status.py`, `gslauncher/pages/sound.py`, `gslauncher/bars.py` (output icon), languages.

**Interfaces, produces:** helper commands `outputs -> [{id, name, kind: "chip"|"bluetooth"|"hdmi", active, level}]`, `output to id`; events `output {id, kind, name, level}`. `Volume.key(step)` acts on the active output.

- [ ] **Step 1: Write the failing tests** against a pretend `wpctl`/`pw-dump` (recorded JSON from the device, kept in `os/tests/data/pw-dump-*.json`):

```python
def test_outputs_from_pipewire(sound): ...                     # chip, a headset; HDMI only with hdmi.dtb
def test_volume_keys_follow_the_output(sound, volume): ...      # chip: amixer as now; headset: wpctl set-volume, nine steps
def test_each_output_keeps_its_level(sound, volume): ...
def test_choosing_an_output_moves_what_plays(sound): ...        # wpctl set-default
def test_pipewire_not_there_is_the_chip(sound): ...             # helper keeps working, as in stage 3
def test_wired_headphones_only_still_never_leaves_the_chip_without_output(): ...   # stage 3's test stays green
```

Pictures: `sound-outputs`, `sound-bluetooth-active`.

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS). The Sound page lists outputs under the knob when there is more than one; Left/Right stays the volume, Up/Down chooses the output, A on the chip keeps "Wired headphones only".
- [ ] **Step 3: Commit** `feat(launcher): choose where sound goes, volume follows it`

### Task 3: Bluetooth sound

**Files:** Modify `gshelper/bluetooth.py` (connect a headset: "sound" is no longer a failure), `gslauncher/pages/bluetooth.py`, `gslauncher/pages/sound.py` (the note of stage 3 goes), `os/tests/test_helper_bluetooth.py`, `test_launcher_bluetooth.py`, `os/base/files/.../brcmfmac*.txt` only if Step 4 says so.

- [ ] **Step 1: Write the failing tests:**

```python
def test_a_headset_connects_and_plays(bz): ...                 # bluetooth-connect -> "ok" when its A2DP profile answers
def test_a_headset_that_goes_brings_sound_back_to_the_chip(sound): ...   # within 3 s (Review Focus 1)
def test_a_paired_headset_that_comes_back_takes_the_sound_again(sound): ...
def test_wifi_does_not_look_for_networks_while_bluetooth_plays(wifi): ...  # only if Step 4 keeps it
```

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS).
- [ ] **Step 3: On the device,** with the owner's headset (already paired, "KAKAO FRIENDS"): the owner switches it on and leaves it beside the GameShell for about 30 minutes; nobody has to listen for Steps 3 and 4. Connect, a game with sound, the headset switched off by the owner at the end: sound back on the speaker within 3 s.
- [ ] **Step 4: Cuts, measured in turns** with `os/probes/bluetooth_link.py` (A, B, A, B, two minutes each, Wi-Fi connected and idle, then while downloading): plain; no scans while sound plays; the coexistence lines; the owner's patch file on the card; the best two together. Keep what wins every pair, write the table into the findings.
- [ ] **Step 5: Commit** `feat: sound over Bluetooth`

### Task 4: HDMI sound and the launcher on a TV

**Files:** Create `os/kernel/patches/0008-sun8i-codec-aif2-copy.patch` (AIF1's clock and format also set on AIF2, as ClockworkPi's 5.15 `515_sound.patch`), `os/tests/test_hdmi_sound.py`. Modify `os/kernel/dts/sun8i-r16-clockworkpi-cpi3-hdmi.dts` (`&codec` with pins PB4, PB5, PB6 as `aif2`; routing AIF1 DA0 to AIF2 ADC; the IT66121 as the codec of that link through `hdmi-codec`), `os/versions.env` (gs14), `gslauncher/display.py`, `os/tests/test_launcher_display.py`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_hdmi_tree_sends_the_sound_to_the_hdmi_chip(): ...     # pins, routing, sound-dai of the bridge
def test_lcd_tree_is_unchanged(): ...                          # and keeps stage 3's always-on output
def test_launcher_fills_a_tv_three_times_larger(): ...         # 1280x720 mode: 960x720 in the middle, black around
def test_launcher_on_a_mode_it_cannot_scale_draws_at_the_top_left(): ...
```

- [ ] **Step 2: Run them** (FAIL), implement, build gs14, run them (PASS).
- [ ] **Step 3: On the device without a TV:** `lcd.dtb` unchanged (speaker sound, logo, menu time); `video=hdmi` without a TV falls back to the screen as before.
- [ ] **Step 4: OWNER with the TV** (in the session at the end): menu on the TV, a game with sound on the TV.
- [ ] **Step 5: Commit** `feat: sound over HDMI, and the launcher on a TV`

### Task 5: Music Player

**Files:** Create `gslauncher/mpd.py` (a client that never blocks the picture, like `client.py`), `gslauncher/pages/{music,music_library,music_playlist}.py`, `os/launcher/files/usr/share/gameshell/mpd.conf`, `os/launcher/files/usr/lib/systemd/user/mpd.service.d/gameshell.conf`, menu entry `files/usr/share/gameshell/menu/97_Music Player.page` with 0.5's icon, `os/tests/test_mpd.py`, `test_launcher_music.py`. Modify languages.

**Interfaces, produces:** `Mpd(path)` with `ask(command, then)`, `events()`, `files()` like `Client`; `music.open(app)`.

- [ ] **Step 1: Write the failing tests** (a pretend MPD on a socket, answering the protocol lines that the pages send):

```python
def test_library_lists_folders_and_music_files(mpd): ...       # as 0.5, sorted, folders first
def test_add_play_remove_clear(mpd): ...                        # every key of classic-apps.md's tables
def test_music_goes_on_when_the_page_is_left(mpd): ...
def test_music_goes_on_during_a_game(mpd, app): ...             # Decision 8, as on 0.5
def test_leaving_the_playlist_does_not_stop_the_music(mpd): ... # differs from 0.5, as the design says
def test_mpd_not_there_or_still_reading(mpd): ...               # the page opens at once and says so (Review Focus 3)
def test_5000_files_and_odd_names(mpd, tmp_path): ...           # opens within 0.5 s, names drawn safely
def test_no_games_part(mpd): ...
def test_spectrum_from_a_fifo(): ...                            # known sine waves land in the right bands, silence is flat
```

Pictures: `music-library`, `music-playlist`, `music-playing`, `music-empty`.

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS).
- [ ] **Step 3: On the device:** a folder of the owner's music, or Debian's free sample sounds when there is none; spectrum at most 20 pictures a second and below 15 % of one core while shown; music goes on in the menu and during a game, mixed with the game's sound; MPD killed: page says so, comes back.
- [ ] **Step 4: Commit** `feat(launcher): Music Player`

### Task 6: TinyCloud

**Files:** Create `gshelper/tinycloud.py`, `gslauncher/pages/tinycloud.py`, `os/launcher/files/etc/samba/smb.conf.d/gameshell.conf` or a full `smb.conf` of ours (whichever Debian's package allows to own cleanly), `files/usr/share/gameshell/words.txt` (2,048 short English words, public domain list), menu entry `98_TinyCloud.page`, `os/tests/test_helper_tinycloud.py`, `test_launcher_tinycloud.py`. Modify `os/base` sshd settings (password logins only while TinyCloud is on), `os/launcher/build.sh` (Depends or Recommends: `samba`, `shairport-sync`).

**Interfaces, produces:** helper commands `tinycloud [to bool] -> {on, key, address, name, usb}`, `tinycloud-new-key`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_off_on_a_new_card(tc): ...
def test_on_makes_a_key_once_and_shows_it(tc): ...             # three words, same after a restart
def test_on_starts_ssh_passwords_samba_and_airplay(tc): ...    # systemctl and smbpasswd calls, nothing through a shell
def test_off_stops_them_and_refuses_passwords_again(tc): ...   # sshd drop-in says PasswordAuthentication no
def test_state_after_a_restart_is_what_the_page_says(tc): ...  # Review Focus 4: switched off while on, units still enabled?
def test_new_key_replaces_the_old_everywhere(tc): ...
def test_ssh_key_file_works_whatever_the_switch_says(): ...
def test_no_wifi_shows_the_usb_address_only(page): ...
```

Pictures: `tinycloud-off`, `tinycloud-on`.

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS).
- [ ] **Step 3: On the device:** from the PC: `ssh cpi@<address>` with the key; `\\<address>\games` in Windows Explorer copies a file both ways (the owner, or `smbclient` from the tools container); AirPlay seen from a phone or `shairport-sync`'s own test; switched off: all three refuse.
- [ ] **Step 4: Commit** `feat(launcher): TinyCloud`

### Task 7: Image, documents, review, the owner's session

**Files:** Create `docs/os/stage-4a-findings.md`, `stage-4a-decisions.md`, `stage-4a-checklist.md`. Modify `README.md`, `os/README.md`, `os/image/README-CARD.txt` (music folder, TinyCloud, AirPlay), the design where a finding changes it.

- [ ] **Step 1:** Build the image; its tests (`test_image.py`): PipeWire, WirePlumber, MPD enabled for `cpi`; lingering on; Samba, shairport-sync and password SSH off; root at most 70 % full.
- [ ] **Step 2:** Full suite, limits on the device, one independent review of the whole branch on the most capable model, its findings fixed with a failing test each.
- [ ] **Step 3: OWNER, session** (about 20 minutes): the headset in a game and back to the speaker; a song in the Music Player while browsing; TinyCloud from the PC; HDMI with sound on the TV if at hand.
- [ ] **Step 4:** finishing-a-development-branch (no push).

## Not in this plan

Stage 4b: Indie Games, Utils (DinguxCommander, Bean), Warehouse, Cave Story, ChocoDM, PICO-8, TIC-80, Love2D, the rest of Home, sound over HDMI, and a smooth launcher on HDMI (owner, 2026-12-15: the menu lags on a 1280x720 TV because `display.put` scales every picture 3x on the CPU; keep the pixel look, let the display engine scale a 320x240 plane, else scale only what changed; pick 1280x720 by name instead of the connector's first mode). Stage 5: the public package source. Stage 6: D.E.O.T. extras.
