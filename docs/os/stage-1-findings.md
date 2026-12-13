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
| HDMI picture | Works: colour bars seen by the owner, right colours, steady. Built-in screen dark meanwhile | Starts at the TV's own 1920x1080 when the cable is in at power-on. Colour bars at 1280x720 (60 Hz) and 640x480 (75 Hz). The menu was drawn 240x135 dots small in a corner and went unseen; gs-base 0.1.3 makes the letters 4 times as big there | Keep it. Switching between screen and TV needs a restart. The launcher has to scale itself to the TV |
| pygame without a desktop | | | |
| RetroArch without a desktop | | | |
| Sleep and waking up | | | |
| Bluetooth sound: PipeWire or bluez-alsa | | | |
| Planet-Busters | | | |
| A browser for GSPLauncher | | | |

## 0.5, for comparison

| System | Game | Frames a second on 0.5 | On the new system |
| --- | --- | --- | --- |

Already known: HDMI **sound** needs another kernel change (mainline cannot feed the second sound port of this chip from
the same stream). It belongs to stage 4.
