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

## Questions that could change the design

| Question | Result | Numbers | Decision |
| --- | --- | --- | --- |
| Headphones mute the speaker | Yes with a plain plug (2 rings). No with a headset plug (3 rings, microphone): tone from both, heard by the owner | Sensor reads 16 with a plain plug, 3 of 3 tries. With the headset plug 0, as with nothing plugged in; it only shows up while sliding in or out. The sensor measures the current through the last contact, and a microphone draws too little. ClockworkPi's 5.15 driver makes the same check; not tried on a 0.5 card | Keep it. A manual "Headphones" switch in Sound (stage 3) |
| HDMI picture | Works at 1280x720 (menu, 3D test and colour bars) and 640x480 (colour bars), right colours, steady, seen by the owner on a 2560x1440 monitor. Built-in screen dark meanwhile. **1920x1080 at 60 Hz shows nothing**, though the kernel reports no error and the 3D test ran at 60 frames a second there | 720p needs a 74 MHz clock, 1080p 148 MHz. ClockworkPi's 5.15 driver only used 720p | Kernel gs4 offers nothing wider than 1280 or above 80 MHz over HDMI, so no program can pick a dark size. gs-base 0.1.3 enlarges the test menu's letters. Switching between screen and TV needs a restart; without the cable the built-in screen comes back by itself (seen by the owner). The launcher has to scale itself |
| pygame without a desktop | Works, as user `cpi`, and hands the screen to another program and back. Keypad not tried yet | 59.6 frames a second for 60 s, 59.4 after the hand-over, longest gap 78 ms, 56 MB of memory (limit set: 60) | Usable for the launcher. Keep an eye on memory |
| RetroArch without a desktop | Debian's own build (1.20.0) draws straight on the screen, as user `cpi`. Sound not judged by ear yet: the test game is silent | Game Boy (gambatte) with 2048-gb (zlib license, github.com/Sanqui/2048-gb, built from source): 59.5 to 59.8 frames a second in one-minute runs, full speed over five minutes, 45 °C at most, 2 sound dropouts in five minutes. 170 packages, about 1.1 GB on the card | Debian's build will do. Its keyboard shortcuts sit on our buttons (B pauses, LK1 restarts, LK5 runs fast): clear them in our settings. The button layout is 0.5's |
| Sleep and waking up | Works from kernel gs5 on. Before, the board description did not say that Wi-Fi keeps its power, and Wi-Fi was dead after waking (`-110`) | Ten sleeps of 20 s in a row: keypad and network back within 2 s each time, backlight and sound card there. Then a sleep of over four hours, ended with a short press of the power button (by the owner): keypad back at once, network after 6 s, 36 °C. Only light sleep (`s2idle`); power use not measured. The clock programs see does not stop, because this chip has no idle driver (`cpuidle`), so after a long sleep systemd thought the log service had hung and restarted it | Possible as the optional extra of stage 6. To solve there: the clock during sleep, so that systemd does not restart services (those with a 3 minute watchdog: log, login, time, udev) |
| Bluetooth sound: PipeWire or bluez-alsa | | | |
| Planet-Busters | | | |
| A browser for GSPLauncher | | | |

## 0.5, for comparison

| System | Game | Frames a second on 0.5 | On the new system |
| --- | --- | --- | --- |

Already known: HDMI **sound** needs another kernel change (mainline cannot feed the second sound port of this chip from
the same stream). It belongs to stage 4.
