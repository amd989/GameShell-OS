# Stage 1: what was measured

Owner's GameShell: AP6212A Wi-Fi/Bluetooth, no working battery. Filled in as the tests run.

## First start

| What | Result |
| --- | --- |
| `gs-check` | |
| Heat test (`heat.py`, 10 minutes, four cores) | |
| Time to the menu (`systemd-analyze`) | |
| Memory free | |
| Broken new kernel falls back to the old one | |
| Update over SSH | |

## Questions that could change the design

| Question | Result | Numbers | Decision |
| --- | --- | --- | --- |
| Headphones mute the speaker | | | |
| HDMI picture | | | |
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
