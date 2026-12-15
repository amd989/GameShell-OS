# Stage 3: what was found and measured

Owner's GameShell (no battery), updated over SSH, December 2026.

## The limits

| What | Limit | Measured |
| --- | --- | --- |
| Menu on the screen after the kernel starts | 12 s (0.5: 11.6 s) | 10.0, 10.0, 10.2 s |
| Button to the changed picture, in lists | 50 ms | 31 ms in the middle. One of 20 took 100 ms |
| Sliding icons | 50 pictures a second | 64 |
| Memory of launcher and helper together | 90 MB | 27 MB |
| Back in the menu after a game ends | 1 s | 0.35 to 0.6 s |
| A list of 3,000 games | opens in 1 s | 1.0 s the first time, then 0.2 s |

## Where the 19 seconds of the start went

Menu on the screen, milliseconds after the kernel starts.

| Step | Menu |
| --- | --- |
| As stage 2's list did it: after the network and the checks of the card | 18,600 |
| Started as soon as the system part can be written to | 12,600 |
| Started as one of the very first programs | 11,900 |
| Kernel with 1000 ticks a second | 9,400 to 10,200 |

The last one is not about speed: the first programs that ask for random numbers waited 2.6 seconds, because the kernel
collects the randomness from its ticks. No check of the card was left out.

Games with 1000 ticks: A 59.9 and C 57.8 pictures a second as before; flat out 206 and 88 instead of 209 and 90.

## What the device showed

| What | Why | Now |
| --- | --- | --- |
| A list skipped entries when tapping fast (found by the owner) | Two presses shortly after each other counted as holding | One press, one entry. 12 fast taps are 12 entries |
| 5.5 s more at each start, 89 MB of memory | SDL loads the whole 3D driver for flat pictures | The launcher talks to the display driver itself |
| No game would have started from the menu | Two settings for the starter were given twice | Found before anybody saw it, with a test |
| The text of the console flashed between menu and game | It was still there underneath | Cleared |
| The last 8 rows of the loading picture stayed black | The kernel keeps a line free for text | Kernel patch |
| No loading picture at all | It only comes with a certain loudness of the kernel's messages | `loglevel=5` with `quiet` |
| "Wrong password" takes 29 s | The Wi-Fi chip only reports "refused", as routers also say to a right password for a moment after a wrong one | Left so. B ends the waiting |
| A Wi-Fi password could have ended up in the log | The helper logged the beginning of a question that failed | Only its name is logged. Found by a test |
| Long names in bold were cut at the end | Every bold letter is a bit wider | Measured as bold |

## What the review found

Somebody who had not seen the work before read all of it at the end. Fixed, each with a test that failed before:

| What | Why |
| --- | --- |
| With a dark screen the launcher used a whole processor core | It wanted to draw a change, was not allowed to, and tried again at once |
| On a new card, a removed emulator could not be brought back | Our packages have no address yet. They are on the card now |
| The plain list could not fetch an update | It has a line for it now |
| An empty battery at a charger that had stopped switched the GameShell off | Only "Charging" counted. Now a connected charger does |
| A launcher that hangs at each start never gave way to the plain list | Only quick crashes were counted |
| "This did not finish" for a moment when an update began | systemd did not know it yet |
| An update over the USB network cut its own connection | The package restarted that network |

## What the owner found

| What | Why | Now |
| --- | --- | --- |
| Every game hung with a black screen, even after a restart | "Headphones only" switched the speaker off, and the plug was not noticed. With no output left the sound chip stopped its clock, and every program that plays sound waited for it for ever. The setting is kept, so it came back after a restart | The headphone amplifier is always in use inside (kernel gs13). Tried with the switch on: sound plays, games run and end |
| "Headphones only" looked like the switch for a Bluetooth headset | The label did not say which kind | "Wired headphones only"; the Sound page says when a paired Bluetooth headset gets its sound |

Also found on the way: with that switch on, headphones with a microphone in the plug had never played anything.

## What was broken on purpose

| What | Result |
| --- | --- |
| Launcher killed in the menu, and while a game runs | Menu back in 3 to 4 s |
| Launcher hangs | Restarted after 21 s |
| Launcher that crashes again and again | The plain list of stage 2 |
| Switched off 5 s into a game | The save is there (NES, PocketSNES+); the games part is taken away after the game has ended |
| Newest kernel destroyed | The one before it runs after 63 s, and the menu is there |
| Helper killed in the middle of an update of the launcher itself | The update went on, the new launcher showed its result |
| `systemctl poweroff` during an update | Refused until it is done |
| Wi-Fi: wrong password, cancelled in the middle, forgotten | The network from before is back, nothing of the wrong one is kept |

Emulators: one removed in 36 s and brought back in 47 s. An update looks for 40 s before it says anything, most of that is
reading Debian's lists.
