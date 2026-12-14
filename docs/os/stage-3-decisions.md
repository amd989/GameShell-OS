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
   every update would bring back the removed ones.*
10. "Headphones only" can take up to 5 seconds to be in force again after a plug was pulled out.
11. Games that are folders (`FILETYPE=dir` in an entry the user made) are not shown. No entry of 0.5 used it.

## Inside

12. The launcher writes its picture to the display driver itself instead of through SDL. SDL loads the whole 3D driver for
    flat pictures: 5.5 s more at each start and 45 MB. *About 200 lines of our own to look after.*
13. The launcher is one of the first programs that start. Network, sound and the games part come later than the menu.
14. The kernel counts time 1000 times a second instead of 100. Its random numbers are then ready 2.8 s earlier.
    *About 1.5 % of the spare speed of games.*
15. An update runs as a unit of its own, so it goes on when it replaces the launcher and its helper.
16. When no launcher is there, the helper switches the screen and the light on. *None.*
17. "Reload UI" replaces the program instead of ending it, so that it does not count as a crash. *None.*
18. NetworkManager and BlueZ are played by programs of our own in the tests. The usual ones cannot refuse a password or ask
    for a code. *They may behave unlike the real ones, so both were also tried on the device.*

## Not tried

- Anything with a battery: this GameShell has none. The messages, the fast blinking and switching off below 2 % are only
  tested by program.
- HDMI with the new launcher.
- Skins of other people, apart from the files of D.E.O.T. that the tests contain.
- The nine translations have not been read by anybody who speaks the language. They are marked in the files.
