# Stage 1 checklist

This image is the base system with a test menu. Games and the launcher come later.

## For the owner: what nobody has tried yet (about 10 minutes)

Screen, buttons, speaker, headphones, TV, power button and sleep were tested on this GameShell already and are not
repeated here (results: `stage-1-findings.md`). What is left is the image itself, as somebody else would get it.

1. Put the card from the GameShell into the computer. Copy `wifi.txt`, `ssh-key.txt` and `bcm43438a1.hcd` from its small
   drive to the desktop.
2. Write `gameshell-os.img.xz` to the card with balenaEtcher or Raspberry Pi Imager. The system on it is replaced. Take
   the card out, put it back in, and copy the three files back to the small drive.
3. Put the card into the GameShell and press the power button.

| | Yes / no |
| --- | --- |
| The test menu comes up by itself, and the top line shows a Wi-Fi address after a while | |
| Pull the USB power without shutting down, three times: it starts again every time | |
| Shut down, card into the computer: Windows opens the drive `GAMES` without asking to format it | |

## For any other GameShell

The three lines above, and:

| | Yes / no |
| --- | --- |
| The picture is steady: no flicker, no rolling lines | |
| Every button shows up in the menu's button test (LK3 and SHIFT only together with another button) | |
| The speaker plays the test sound; with headphones in it is silent and they play; with them out it plays again | |
| HDMI cable in, restart: the menu is on the TV. Cable out, restart: it is back on the built-in screen | |
| A short press on the power button shuts down, the next one starts again | |
| Wi-Fi is connected again after a restart, without doing anything | |

Known: headphones with a microphone (3 rings on the plug) do not silence the speaker, and there is no sound over HDMI
yet. If the card was used with GameShell OS before, the games on it are kept.
