# Stage 1 checklist

For the owner of the GameShell, about half an hour. This image is the base system with a test menu; games and the
launcher come later. Answer yes or no, and write down anything odd.

You need: a spare card (**everything on it is erased**), a computer, headphones with a plain plug (2 rings, no
microphone), an HDMI cable and a TV or monitor.

## 1. The card

1. Write `gameshell-os.img.xz` to the spare card with balenaEtcher or Raspberry Pi Imager. Keep your 0.5 card as it is.
2. Take the card out and put it back in. Windows shows a drive with `wifi.txt` and `ssh-key.txt`. Fill in both.
3. Put the card into the GameShell and press the power button. The first start takes longer, because it prepares the card.

| | Yes / no |
| --- | --- |
| The test menu comes up by itself | |
| How many seconds from pressing power to the menu, on the **second** start? | |

## 2. Screen, buttons, sound

| | Yes / no |
| --- | --- |
| The picture is steady: no flicker, no rolling lines | |
| Every button shows up in the menu's button test (LK3 only together with another button) | |
| The speaker plays the test sound | |
| With the plain headphones in, the speaker is silent and the headphones play | |
| With the headphones out, the speaker plays again | |

Headphones **with** a microphone do not silence the speaker. That is known; the launcher gets a switch for it.

## 3. TV

Plug the HDMI cable in, then restart.

| | Yes / no |
| --- | --- |
| The menu is on the TV and readable | |
| With the cable out and after a restart, the menu is back on the built-in screen | |

Sound over HDMI does not work yet. It comes in stage 4.

## 4. Power and Wi-Fi

| | Yes / no |
| --- | --- |
| A short press on the power button shuts down, the next one starts again | |
| Wi-Fi is connected again after a restart, without doing anything | |
| Pull the USB power without shutting down, three times: it starts again every time | |

## 5. The games drive

Shut down, put the card into the computer.

| | Yes / no |
| --- | --- |
| Windows opens the drive `GAMES` without asking to format it | |
| Copy any file to it. Back in the GameShell, the file is there | |
