# Spike: Linux 6.18 on the GameShell's own screen

Throwaway. It answers one question: can a current kernel drive the GameShell's LCD without flicker?

Debian 13, Linux 6.18.67 LTS, U-Boot 2026.07, and a test menu worked with the keypad.

## Build

    ./build.sh      # needs Docker only; writes out/gameshell-test.img.xz

## Try it

Write `out/gameshell-test.img.xz` to a spare microSD card with balenaEtcher (this erases the card). After a minute
the card's small `GAMESHELL` partition holds `gs-log.txt`, and `reached-*` files showing how far the boot got.
The `README.txt` there explains the optional Wi-Fi and SSH files.

## Status

First run on a real GameShell (2026-12-12, divider 6):

| Part | Result |
| --- | --- |
| LCD, backlight | work, no flicker in the still patterns |
| Keypad | works; LK3 is a second Shift and sends nothing alone |
| 3D chip | draws; the test ended early (its input was `/dev/null`, which `kmscube` takes as "stop") |
| Wi-Fi | failed: the unit has an AP6212A (chip A1), the card only had settings for the AP6212 (A0) |
| Bluetooth | chip answers; no A1 patch file on the card |
| Speaker, battery | not confirmed; the power chip reported no battery |

Second run, same day, second image, read from the device over SSH:

| Part | Result |
| --- | --- |
| Moving pattern | page flips work, no tearing reported |
| Keypad | every button seen, and Shift with Select and Start |
| 3D chip | Mali-400 through Lima, 59.7 frames a second, the panel's full rate |
| Wi-Fi | connected, SSH works |
| Speaker | playback ran without errors |
| Battery | the AXP223 itself reports none (detection on, 0 V): unplugged, flat or a bad contact, not the driver |
| Bluetooth | chip answers, not paired with anything; still no 26 MHz A1 patch file |

**The answer is yes:** a current kernel drives this LCD without flicker.

For the real build: turn on `CONFIG_SUN4I_GPADC`. Without it there is no CPU temperature, so nothing slows the CPU down
when it gets hot. Do this before running emulators.

Left out: HDMI, headphone detection (the speaker stays on), suspend, growing the card to its full size.

## Learned so far

- ClockworkPi's device tree never sets up the LCD data pins; its old U-Boot did. With a modern U-Boot the device tree must.
- Mainline lets the A33 LCD clock divider start at 1. D.E.O.T.'s flicker fix raised that to 6. Here it is `dclk=` in `gs.txt`.
- The keypad is a plain USB keyboard on the internal port, powered through PL2.
- There are two Wi-Fi modules: AP6212 (firmware `brcmfmac43430a0`) and AP6212A (`brcmfmac43430`). Ship files for both.
- Debian's `BCM43430A1.hcd` is for the Raspberry Pi's 37.4 MHz crystal. The AP6212A runs at 26 MHz: do not use it.
- Debian's Wi-Fi country rules carry Debian's signature by default; a plain kernel needs the `-upstream` alternative.

## Credits

Device tree base, U-Boot settings and Wi-Fi settings: [PSPExp](https://github.com/pleft/PSPExp) (MIT).
Panel registers, timings and backlight protocol: ClockworkPi's 5.15 patches (`Code/Kernel/v0.6`).
Flicker fix: javelinface's D.E.O.T. kernel.
