# Stage 3: decisions made while building

Choices the plan did not settle, or that differ from it, each with what it costs if it was wrong. The twenty decisions
that were made before are in the [plan](../superpowers/plans/2026-12-14-stage-3-launcher.md).

## What the player notices

1. One press of up or down is always one row. Only holding the button gets faster. (Owner)
2. The loading picture with LOADING... is back, ClockworkPi's splash is not, and the text while starting is hidden. (Owner)
3. A message without an end waits for a button, and that button does nothing else. *One press more.*
4. A wrong Wi-Fi password is said after about 30 seconds. The chip only reports "refused", which a router also says for a
   moment to a right password. B ends the waiting at any time.
5. Forgetting the network in `wifi.txt` says that it will be back after the next start. The file is not changed.
6. Only a Bluetooth device that the player chose can pair. One that asks by itself is refused.
7. The gateway switch adds the way over USB in front of the one over Wi-Fi. "Clear All" takes only ours away; 0.5's left
   the GameShell without any.
8. With the cable and without Wi-Fi, names are asked at the computer, then at 1.1.1.1. *Cloudflare sees these names, only
   in that case.*
9. An emulator that is new in a later version has to be fetched once in "Retroarch cores manager". *The other way round
   every update would bring back the removed ones.* The packages of our own emulators are on the card (13 MB), so that a
   removed one can be brought back before there is a public address for updates, and without Wi-Fi.
10. "Wired headphones only" can take up to 5 seconds to be in force again after a plug was pulled out.
11. Games that are folders (`FILETYPE=dir` in an entry the user made) are not shown. No entry of 0.5 used it.

## Inside

12. The launcher writes its picture to the display driver itself instead of through SDL. SDL loads the whole 3D driver for
    flat pictures: 5.5 s more at each start and 45 MB. *About 200 lines of our own to look after.*
13. The launcher is one of the first programs that start. Network, sound and the games part come later than the menu.
14. The kernel counts time 1000 times a second instead of 100. Its random numbers are then ready 2.8 s earlier.
    *About 1.5 % of the spare speed of games.*
15. An update runs as a unit of its own, so it goes on when it replaces the launcher and its helper.
16. The plain list that appears when the launcher cannot run has a line "Update", because an update may be the cure. It
    appears after four starts within five minutes. *Up to four minutes of waiting when the launcher hangs at each start.*
17. When no launcher is there, the helper switches the screen and the light on. *None.*
18. "Reload UI" replaces the program instead of ending it, so that it does not count as a crash. *None.*
19. NetworkManager and BlueZ are played by programs of our own in the tests. The usual ones cannot refuse a password or ask
    for a code. *They may behave unlike the real ones, so both were also tried on the device.*

## Small things left for later

Found by the review at the end, none of them likely to be met:

- A game whose name is not valid text (impossible on the GAMES drive) closes the list of its system.
- Cancelling twice in a row while Wi-Fi goes back to the old network can leave it without one, until it connects by itself.
- When the helper is gone, the countdown to switching off stays on the screen at 0.
- A language file that breaks the launcher is kept as the choice. Ours are tested.
- A skin that does not fit on the system part leaves a half copy behind.
- Files of nonsense made on purpose (100,000 brackets) stop the start; ordinary damaged ones do not.
- `gs-launcher` does not say which version of `gs-games` it needs. Updates install both together.
- Cards from before stage 3 keep 75 MB of fonts that a new card does not have.
- A keypad that vanishes at the very moment it is read, or a display that is too slow to confirm a picture, restarts the
  launcher (3 seconds). The second matters for HDMI, which has not been tried.
- A program left behind by a package could keep the next update waiting for ten minutes.
- Volume keys work only after the system bus is there, some seconds after the menu.
- Deleted games go to `.Trash` in their folder and still take room.

## Not tried

- Anything with a battery: this GameShell has none. The messages, the fast blinking and switching off below 2 % are only
  tested by program.
- HDMI with the new launcher.
- Skins of other people, apart from the files of D.E.O.T. that the tests contain.
- The nine translations have not been read by anybody who speaks the language. They are marked in the files.
