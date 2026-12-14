# Stage 1: what was measured

Owner's GameShell: AP6212A Wi-Fi/Bluetooth, no working battery. Filled in as the tests run.

## First start

| What | Result |
| --- | --- |
| `gs-check` | Nothing bad, on kernels gs1 and gs3. Battery not detected, as expected |
| Heat test (`heat.py`, 10 minutes, four cores) | PASS. 31 °C to 59 °C at 1008 MHz, still rising slowly at the end. It never reached 75 °C, so slowing down was shown by asking for it (120 MHz), not by heat |
| Time to the menu (`systemd-analyze`) | 17 to 18 s (kernel 3 s), without the time before Linux. A restart over SSH takes 42 to 45 s until SSH answers |
| Memory free | 924 of 1000 MB at the menu |
| Broken new kernel falls back to the old one | Yes, by itself, 53 s after the restart. Repairing it did not stick at first: `gs-boot-ok` put the old choice back at shutdown. Fixed in gs-base 0.1.2, and break, fall back, repair was repeated on the device |
| Update over SSH | gs1 to gs3 and gs-base 0.1.1 to 0.1.2, gs1 kept as `prev`. With no TV plugged in, gs3 (which knows HDMI) stays on the screen |
| Power button | Short press shuts down, next press boots (seen by the owner). No logo yet: stage 3 |
| The final image on a freshly written card | Starts by itself into the test menu, with Wi-Fi from `wifi.txt` and the Bluetooth patch file from the card (owner, and `gs-log.txt`). `gs-check` all good, 931 of 1000 MB free, 458 MB used on the system part. Games from before the card was written were still there |
| USB power pulled three times without shutting down | Starts again every time (owner). The log of a start after that: system part recovered by itself, nothing failed |
| `GAMES` in Windows | Opens without an offer to format it (owner). Windows 11 sees it as exFAT, healthy |

## Questions that could change the design

| Question | Result | Numbers | Decision |
| --- | --- | --- | --- |
| Headphones mute the speaker | Yes with a plain plug (2 rings). No with a headset plug (3 rings, microphone): tone from both, heard by the owner | Sensor reads 16 with a plain plug, 3 of 3 tries. With the headset plug 0, as with nothing plugged in; it only shows up while sliding in or out. The sensor measures the current through the last contact, and a microphone draws too little. ClockworkPi's 5.15 driver makes the same check; not tried on a 0.5 card | Keep it. A manual "Headphones" switch in Sound (stage 3) |
| HDMI picture | Works at 1280x720 (menu, 3D test and colour bars) and 640x480 (colour bars), right colours, steady, seen by the owner on a 2560x1440 monitor. Built-in screen dark meanwhile. **1920x1080 at 60 Hz shows nothing**, though the kernel reports no error and the 3D test ran at 60 frames a second there | 720p needs a 74 MHz clock, 1080p 148 MHz. ClockworkPi's 5.15 driver only used 720p | Kernel gs4 offers nothing wider than 1280 or above 80 MHz over HDMI, so no program can pick a dark size. gs-base 0.1.3 enlarges the test menu's letters. Switching between screen and TV needs a restart; without the cable the built-in screen comes back by itself (seen by the owner). The launcher has to scale itself |
| pygame without a desktop | Runs as user `cpi` and hands the screen to another program and back. **The picture was black until kernel gs8**: SDL marks every dot as see-through (ARGB8888, alpha 0), and the display obeyed that even with nothing behind. The first test counted frames only, so it missed this; the owner found it. Patch 0005 makes the lowest layer solid, for all programs. With it the owner worked through the button screen (`buttons.py`): all 16 arrive. LK3 and Shift send nothing alone, they change what the others send | 59.6 frames a second for 60 s, 59.4 after the hand-over, longest gap 78 ms, 56 MB of memory (limit set: 60) | Usable for the launcher. Keep an eye on memory |
| RetroArch without a desktop | Debian's own build (1.20.0) draws straight on the screen, as user `cpi`. Sound not judged by ear yet: the test game is silent | Game Boy (gambatte) with 2048-gb (zlib license, github.com/Sanqui/2048-gb, built from source): 59.5 to 59.8 frames a second in one-minute runs, full speed over five minutes, 45 °C at most, 2 sound dropouts in five minutes. 170 packages, about 1.1 GB on the card | Debian's build will do. Its keyboard shortcuts sit on our buttons (B pauses, LK1 restarts, LK5 runs fast): clear them in our settings. The button layout is 0.5's |
| Sleep and waking up | Works from kernel gs5 on. Before, the board description did not say that Wi-Fi keeps its power, and Wi-Fi was dead after waking (`-110`) | Ten sleeps of 20 s in a row: keypad and network back within 2 s each time, backlight and sound card there. Then a sleep of over four hours, ended with a short press of the power button (by the owner): keypad back at once, network after 6 s, 36 °C. Only light sleep (`s2idle`); power use not measured. The clock programs see does not stop, because this chip has no idle driver (`cpuidle`), so after a long sleep systemd thought the log service had hung and restarted it | Possible as the optional extra of stage 6. To solve there: the clock during sleep, so that systemd does not restart services (those with a 3 minute watchdog: log, login, time, udev) |
| Bluetooth sound: PipeWire or bluez-alsa | Both play to the owner's headset, five minutes each, as a service without a desktop. **Both have cuts now and then** (owner: PipeWire "cut off a couple times", bluez-alsa more at the beginning, then normal, and much louder). See below | Processor, all four cores: PipeWire 15 %, bluez-alsa 5 %. The chip had no address of its own (`AA:AA:AA:AA:AA:AA`); gs-base 0.1.4 gives it one | PipeWire, for now: it can move sound that is already playing between speaker, headphones, HDMI and Bluetooth. It needs two things from us: `monitor.bluez.seat-monitoring = disabled` (else no Bluetooth for a service), and a description of our sound chip (it takes the speaker for unplugged and offers no output). If that fails or costs too much: bluez-alsa |
| Planet-Busters | **Runs**: the program from 0.5's card (built for Debian 9), inside `cage`, played by the owner for two minutes: buttons, sound and speed all good | One processor core of four fully used, about 50 °C. All libraries found | Keep it. It needs three settings when started: old libraries may use a stack that runs code (`GLIBC_TUNABLES=glibc.rtld.execstack=2`, for this program only), the sound chip by name (`AUDIODEV=plughw:0`), and `SDL_AUDIODRIVER=alsa` |
| A browser for GSPLauncher | **Works** from kernel gs7 on: `cog` (WPE WebKit) inside `cage`, its sandbox on, the game fills the screen exactly (seen in a picture of the screen). Straight on the screen (`--platform=drm`) it loads the game too, but reports `failed to create framebuffer`; not looked at. Owner: Breakout all good (it has no sound), Pacman with sound | Frames a second, counted by the page: Breakout 56 to 58, Invaders 57 to 59, Pacman 55 to 57, Infinite Mario 54 to 55 after 25 s of loading at 3 to 15. At most 203 MB of memory (limit set: 400), about 50 °C | `cog` inside `cage`; no Chromium needed. The kernel lacked two things the sandbox needs: user namespaces and IPC namespaces. The launcher must drop the login's one special right (`setpriv --ambient-caps=-all`), and must end `cog` itself: it outlives the service that started it, and the next one would hand its page to the old one. Sound: WebKit goes through PipeWire's PulseAudio door when it is there, and PipeWire without a description of our sound chip plays into a "Dummy Output", so nothing is heard. With PipeWire off it plays through ALSA |

### Cuts in Bluetooth sound

Wi-Fi and Bluetooth share one chip and both use 2.4 GHz. `bluetooth_link.py` measures how long each sound packet waits
for the radio, a minute per line (bluez-alsa, about 5,100 to 5,300 packets a minute). The headset lay next to the
GameShell. Packets that waited over 0.2 s:

| Wi-Fi | First run | With the Raspberry Pi's three lines | Afterwards, without them |
| --- | --- | --- | --- |
| Connected, idle | 106 | 130 | 0 |
| Looking for networks | 521 | 441 | |
| Downloading | 1,583 | 1,522 | |
| Off | 0 | 0 | |
| Connected, idle again | 222 | 0 | |
| Connected, power saving off | | | 0 |

- With Wi-Fi off it was perfect every time, also between two bad minutes. So the cuts need our own Wi-Fi.
- With Wi-Fi idle they come and go, on the same network, channel and signal. The cause of that is not known.
- The three lines (`btc_mode=1`, `btc_params1=0x7530`, `btc_params8=0x4e20` in the Wi-Fi settings file) are neither
  proven nor ruled out, because good and bad minutes also took turns without them. Not used.
- Wi-Fi suffers too: while sound played, SSH often did not get through and downloads hung for minutes.
- **The patch file from 0.5's card helps.** Wi-Fi connected and idle, switched in turns, the chip started anew each time
  (two minutes each; the second "without" failed to connect to the headset and counts for nothing):

  | Patch file | Packets over 0.2 s | Longest wait |
  | --- | --- | --- |
  | without | 64, 301 | 443, 1,628 ms |
  | with | 53, 26 | 254, 262 ms |
  | with | 29, 6 | 257, 241 ms |
  | without | 69, 168 | 455, 422 ms |
  | with | 14, 38 | 243, 262 ms |

  Every minute with it was better than every minute without. The waits get shorter, they do not vanish, and nobody has
  listened yet. Idle minutes without it had also been clean on another day (0 above), so these are not fixed numbers.
  The kernel loads it as `brcm/BCM43430A1.hcd` and then reports `BCM43438A1 26MHz AP6212A1_CL1`, build 0106. Not in our
  image: no right to pass it on found yet. Instead, whoever has a 0.5 card can copy it to the first part of the new
  card; gs-base 0.1.5 uses it from the next start on (tried on the device, also taking it away again).
- To do when Bluetooth gets its settings screen: try changes in turns (A, B, A, B), several times each. Candidates: the
  three lines, no looking for networks while sound plays, both together with the patch file.
  0.5 cannot be compared: it has no Bluetooth sound. Its card does have the patch file.

## 0.5, for comparison

Read over SSH from the owner's card, its own RetroArch 1.8.1 and emulators, each game from its start without any
button pressed. "Normal" is what a player gets (2,400 frames less 600, so that starting up does not count). "Flat out"
is without waiting for screen or sound (4,800 less 600): what is above 60 there is spare speed.

| System | Game (emulator) | 0.5, normal | 0.5, flat out | New system, normal | New system, flat out |
| --- | --- | --- | --- | --- | --- |
| Super Nintendo | game A (snes9x2005_plus) | 63.0 | 81.4 | stage 2 | |
| Super Nintendo | game B, with the Super FX 2 chip (snes9x2005_plus) | 59.5 | 71.7 | stage 2 | |
| Game Boy Advance | game C (mGBA) | **43.9** | 46.6 | 57.8 | 88.7 |
| Game Boy Advance | game D (mGBA) | **47.4** | 47.4 | 59.6 | 86.5 |
| Game Gear | game E (Gearsystem) | 78.4 | 79.0 | stage 2 | |

- New system: Debian's RetroArch 1.20.0 and mGBA 0.10.5, same games, same length. "Flat out" draws no picture there,
  because the screen always waits for its turn; so it shows the emulator's own spare speed and is not the same test as
  on 0.5. About 50 °C.
- "stage 2": Debian does not pack snes9x2005_plus and Gearsystem. We build them in stage 2; time them then, with 0.5's
  numbers as the least to reach.
- Game Boy Advance with mGBA is too slow on 0.5 (a game needs 60). The Game Gear game runs too fast: 0.5 does not hold
  it at 60. Neither is something to copy.
- Only these three systems could be compared.

| | 0.5 | New system |
| --- | --- | --- |
| Linux, Debian | 5.3.6, Debian 9 | 6.18.67, Debian 13 |
| Start, as `systemd-analyze` counts it (without the time before Linux, and not when the menu is drawn) | 11.6 s | 17 to 19 s |
| Memory available at the menu | 796 of 1004 MB | 924 of 1000 MB (the test menu, not the launcher yet) |
| Processor speed | always 1008 MHz | 120 to 1008 MHz as needed |
| Bluetooth sound | no program for it is installed | works, with cuts (above) |
| Bluetooth patch file for chip A1 | yes (`bcm43438a1.hcd`, 33,376 bytes, loaded with `brcm_patchram_plus`) | no, and no right to ship it found yet |
| The three Wi-Fi lines that make room for Bluetooth | no | no |

Already known: HDMI **sound** needs another kernel change (mainline cannot feed the second sound port of this chip from
the same stream). It belongs to stage 4.
