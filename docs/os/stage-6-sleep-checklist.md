# Stage 6 checklist, part 2c: Sleep

Before the second boot loader was packed, on 2026-12-24: built from the files in the repository, it slept and woke ten times out of
ten, restarted by itself when nobody reported after waking, and switched single cores off and on 354 times without a mistake.

The round on the owner's GameShell, in this order. Each step has to pass before the next. If one wake in step 3 fails, nothing is
released until the cause is known.

| Step | | Expected | Result |
| --- | --- | --- | --- |
| 0 | A stopped program with a short watchdog; the power button while the helper holds its lock | The program lives on; the GameShell does not switch itself off | Good, 2026-12-25 |
| 1 | Ten starts the new way and ten the old way, timed; restart and shut down from the new way | All reach the menu | All 20 reached the menu: 32.3 s on average the new way, 30.7 s the old way. Switched off from the new way it drew 0.0 A, and started the new way again |
| 2 | A boot loader that hangs at once, one that finds no start script, a damaged Crust, a missing file | The menu each time, without a hand on the power | The menu each time, after 32 to 65 s; the new way again with the good files |
| 3 | 100 short sleeps at the menu, woken by the clock | 100 wakes, the same menu, no error in the log, Wi-Fi back | The first run ended after 9: the wakes were good, but the helper ended when the keypad went away while it was looked at. Corrected; then 100 of 100 in 25 minutes |
| 3 | The button twice, quickly: the second press while it is still going to sleep | It is awake again within two seconds, and does not wake by itself later | Good: awake 1.1 s later |
| 3 | A running game sleeps through three looks at the battery | It has not moved on | Good (RetroArch): 0.1 s of processor time in 49 s |
| 4 | A game of each kind: RetroArch, SDL (OpenTyrian), 3D (FreeDM), LÖVE, a program of Home | Each goes on; MENU held ends each | All five (TIC-80 for Home): picture and sound went on, MENU held ended each |
| 5 | Eight hours asleep, woken by the button. The owner reads the meter, with the green light and once without | It wakes; the numbers go into the guide | Good at the second try, 2026-12-26: 16 half hours in a row, woken by the clock each time instead of the button, the menu and Wi-Fi there afterwards. The first try ended after two hours with a restart, most likely a moment without USB power while the GameShell was moved (see the decisions). 0.05 A, read before, with the green light on; without the light not measured |
| 6 | On the Balanced profile: the button at 2 in "System shutdown in", then the button again | The menu, and it does not switch off | Not tried: the countdown never comes on USB power, and this GameShell has no battery. Automatic tests only |
| 6 | The button during `gs-update` over SSH | It refuses, and the green light blinks fast | Asked for from the menu's side, it refuses and says why, also at 4 % battery. The button and the light: automatic tests only |
| 6 | A wake that fails, once and twice in a row; the power pulled while asleep | It restarts and says so; the button switches off again; nothing is said after the pulled power | Good, all three |
| 7 | Sleep at 1200 MHz | Normal speed asleep, 1200 MHz afterwards | Good: 1008 MHz from the way down until waking, then 1200 |
| 8 | On the TV, and with a Bluetooth headset | What does not come back is written down, and the owner decides | Not tried. The guide says so |
| 9 | The owner plays: sleeps in the middle of a game, wakes it, plays on | The sound is back, and the buttons work | "Yes, all good" |

For the owner, with the buttons:

| Where | | Yes / no |
| --- | --- | --- |
| First start after the update | The message about the power button is clear | Yes, at the second look. The first time it was gone unseen; now it stays until it is closed |
| Home | Sleep and its picture are easy to find, and nobody takes it for Power Off | Not asked |
| Power Off | Y Sleep makes sense | Not asked |
| Settings, Power Button | Clear without an explanation | Used, not asked |
| Asleep | The green light says enough | Not asked |
