# Stage 6 checklist, part 2c: Sleep

Before the second boot loader was packed, on 2026-12-24: built from the files in the repository, it slept and woke ten times out of
ten, restarted by itself when nobody reported after waking, and switched single cores off and on 354 times without a mistake.

The round on the owner's GameShell, in this order. Each step has to pass before the next. If one wake in step 3 fails, nothing is
released until the cause is known.

| Step | | Expected | Result |
| --- | --- | --- | --- |
| 0 | A stopped program with a short watchdog; the power button while the helper holds its lock | The program lives on; the GameShell does not switch itself off | |
| 1 | Ten starts the new way and ten the old way, timed; restart and shut down from the new way | All reach the menu | |
| 2 | A boot loader that hangs at once, one that finds no start script, a damaged Crust, a missing file | The menu each time, without a hand on the power | |
| 3 | 100 short sleeps at the menu, woken by the clock | 100 wakes, the same menu, no error in the log, Wi-Fi back | |
| 3 | The button twice, quickly: the second press while it is still going to sleep | It is awake again within two seconds, and does not wake by itself later | |
| 3 | A running game sleeps through three looks at the battery | It has not moved on | |
| 4 | A game of each kind: RetroArch, SDL (OpenTyrian), 3D (FreeDM), LÖVE, a program of Home | Each goes on; MENU held ends each | |
| 5 | Eight hours asleep, woken by the button. The owner reads the meter, with the green light and once without | It wakes; the numbers go into the guide | |
| 6 | On the Balanced profile: the button at 2 in "System shutdown in", then the button again | The menu, and it does not switch off | |
| 6 | The button during `gs-update` over SSH | It refuses, and the green light blinks fast | |
| 6 | A wake that fails, once and twice in a row; the power pulled while asleep | It restarts and says so; the button switches off again; nothing is said after the pulled power | |
| 7 | Sleep at 1200 MHz | Normal speed asleep, 1200 MHz afterwards | |
| 8 | On the TV, and with a Bluetooth headset | What does not come back is written down, and the owner decides | |
| 9 | The owner plays: sleeps in the middle of a game, wakes it, plays on | The sound is back, and the buttons work | |

For the owner, with the buttons:

| Where | | Yes / no |
| --- | --- | --- |
| First start after the update | The message about the power button is clear | |
| Home | Sleep and its picture are easy to find, and nobody takes it for Power Off | |
| Power Off | Y Sleep makes sense | |
| Settings, Power Button | Clear without an explanation | |
| Asleep | The green light says enough | |
