# Stage 1: decisions made while building

Choices the plan did not settle, or that differ from it, each with what it costs if it was wrong. In the order they
were made.

## Work and build

1. Built in the existing checkout on a branch of its own. *If wrong: nothing lost.*
2. The image takes our packages as files; the package repository came one step later. *If wrong: none, same packages.*
3. The kernel also has USB storage, joysticks and Sony, Nintendo and Xbox controllers. *About 200 KB more.*
4. Two compression options are left to the kernel to pick by itself. *None, the build checks the result.*
5. Commits waited until they could be signed; signing was never skipped. *For one night the work was on one disk only.*
6. The older GameShell's Bluetooth patch file was left out of the history that will become public. *An old test image
   can no longer be built from this repository.*

## Starting and kernels

7. Only a kernel that has started well once becomes the way back. *The way back may be two releases old.*
8. The only kernel on a card is never replaced in place. *7 MB more.*
9. Switching off early does not count as a failed start. *A kernel that hangs later still counts as good.*
10. "Start over after a failed start" is tested with half a kernel in the simulator, and with a broken one on the device.
    *None seen.*
11. The green light goes on before Linux runs. *None.*
12. The startup script is updated with the system. *A bad script would need a new card, so it is written only when changed.*
13. The bootloader itself is never updated on a running device. *Fixes to it need a new card.*
14. The broken kernel test ran only after there was a second kernel. *None.*
15. Any kernel that keeps running counts as good, even with a dark screen, because no program can see the panel.
    *Then `kernel=prev` has to be written into `gs.txt` by hand. The launcher can ask in stage 3.*

## Card, Wi-Fi, updates

16. A games part without a file system is reported and left alone, not mounted. *It must be formatted in a PC.*
17. Writing the image again keeps the old games part. *An old broken one stays too.*
18. Unusual network names are stored as numbers, as NetworkManager wants them. *None, tested.*
19. User `cpi` can become root without a password. *A hole in a browser or emulator is then a hole in the system. To be
    looked at again before the first release.*

## Screen, TV, sound

20. Headphones are asked for four times a second instead of waiting for a signal. *A little more work for the processor.*
21. The address range for that was changed in the driver, not in the device tree. *None.*
22. If the HDMI plug cannot be read, the built-in screen is used. *`video=hdmi` still works by hand.*
23. HDMI without sound for now; sound comes in stage 4. *One more kernel change then.*
24. The HDMI chip is checked through its driver's message only. *None.*
25. No 1080p over HDMI, not even at 30 Hz. *No 1080p video playback.*
26. Headphones with a microphone cannot be noticed, so the launcher gets a switch (stage 3). *One menu line.*
27. Black pictures from SDL programs were fixed in the kernel, not in each program. *No see-through over black.*

## Measurements

28. The baseline of 0.5 waited for the owner instead of being guessed. *None.*
29. Slowing down at 75 °C was shown by asking for it, because ten minutes of work never got that hot. *To be watched again
    with emulators.*
30. Sound without gaps stays open, because the test game was silent. *Crackling would show up in stage 2.*
31. The 0.5 card was recognised by its network address and system, not by a remembered key. *None seen.*
32. Games were timed by a script instead of by reading a counter. *None, the same script runs on both systems.*
33. Super Nintendo and Game Gear are timed in stage 2, when their emulators are built. *A speed problem shows up later.*
34. The start was not timed with a phone. *The seconds before Linux are missing in the comparison.*
35. Planet-Busters was ended by the clock, not by its own quit button. *Holding MENU will end it in stage 3.*
36. The independent review ran before the owner's last test, so that fixes did not mean another card. *The reviewer did
    not see that test's results.*

## Bluetooth and browser

37. No patch file for either Bluetooth chip is shipped, because the license is not settled. Users can bring their own.
    *More cuts without one.*
38. Bluetooth takes the Wi-Fi address plus one, because the chip has none of its own. *Pair again.*
39. PipeWire for now, not bluez-alsa. *Swapping it costs some work; it uses 15 % of the processor instead of 5 %.*
40. The cause of the cuts is left to the Bluetooth work. *Sound stays imperfect with Wi-Fi on until then.*
41. The kernel supports a browser's sandbox, as Debian's own does. *One option to switch off.*

## Small things left for later

- `gs-card` may look for the games part before the system has announced it.
- `gs-kernel-install` reports success when `/boot` is not mounted on a running device.
- `gs-log.txt` contains the Wi-Fi address and a public IPv6 address, though it is meant to be shared.
- `os/deploy.sh`: a power cut at the wrong moment blocks updates until the next deploy.
- Two outdated comments in the main device tree.

## Before this repository becomes public

- The owner's name and e-mail are in every commit.
- Older commits of the findings name the games that were timed.
- Check that the license line of the device tree fits the parts taken from ClockworkPi.
