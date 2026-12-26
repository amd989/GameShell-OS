# Stage 6, part 2c: Sleep. What was measured, and decisions made while building

The design is [2026-12-24-stage-6-sleep-design.md](../superpowers/specs/2026-12-24-stage-6-sleep-design.md). Each decision
says in italics what it costs if it was wrong. The round on the GameShell is in
[stage-6-sleep-checklist.md](stage-6-sleep-checklist.md).

**All numbers come from one GameShell, with a heatsink, on USB power, without a battery.** They say nothing certain about
another one.

## Measured (2026-12-24)

- 0.17 to 0.20 A at 5.1 V awake in the menu, 0.05 A in deep sleep, about 0.08 A in the kernel's light sleep.
- Built from the files in this repository, the second boot loader and Crust slept and woke ten times out of ten. A wake that
  nobody reported restarted the GameShell by itself after about 36 seconds, and left its sign.
- The first clean build froze when single cores were switched off and on, in the second round. The lock that it had borrowed let
  two cores write to Crust at once. With a lock of our own (`os/sleep/uboot/0004-one-core-at-a-time.patch`) 354 cores were
  switched off in 118 rounds without a mistake.

## Decisions

1. **The second loader sets the watchdog anew when it finds it.** U-Boot's driver would stop it there, and it would be off until
   the start script has been read. Nothing feeds it, so a loader that waits for ever for its script restarts as well. *This loader
   is a little different from the one that slept ten times. The round has 100 more sleeps for it.*
2. **The first loader checks the second one's file before it starts it,** and notes the attempt before that. *A tenth of a second
   at every start.*
3. **Crust's 25 seconds are 36.** It counts a clock as 1 MHz that runs at about 0.7. The files that were proven stay as they are.
   *Eleven seconds more in the dark after a wake that failed.*
4. **Crust leaves its sign also when a fault of its own restarted the GameShell.** *One message too many.*
5. **`/run/gs-sleeping` is written before anything is stopped.** The note on the card comes later, and a helper that ends between
   the two would leave the game stopped for ever. *One more file.*
6. **The launcher refuses to run beside an older `gs-base`** (`Breaks`), because both ask the same question there: can this start
   sleep? *Somebody who updates one package by hand is told to update both.*
7. **The guide says 17 hours for a full 1200 mAh battery, calculated:** 4.4 Wh against 0.26 W. What the board loses between
   battery and chip is not in it. *It lasts shorter than we say.*
8. **A press on the way into sleep makes the kernel refuse** (`os/kernel/patches/0010-a-press-keeps-it-awake.patch`). Its driver
   only noted the key, and the GameShell would have slept on and woken by itself at the next look at the battery. *A press in the
   few hundredths of a second before the kernel begins to stop programs is still noticed too late.*
9. **The menu hears "awake" before it goes on.** Its clock runs on for about three seconds with every sleep, and a countdown to
   switching off would end in them. *None known.*
10. **No sleep while any `gs-update` runs,** also one over SSH that the menu does not know of, and Power Off waits for it too. An
    `apt` started by hand does not count: it stands still during the sleep and goes on afterwards. *Its connection over SSH may
    break.*
11. **An update goes on when the start script or the files for sleep do not fit on the card's first part.** A new kernel that does
    not fit still ends it with an error, as before: nobody should believe that they have a kernel that is not there. *The next
    update fails as well until there is room.*
12. **A message about Sleep counts as read when it is closed,** not when it is shown. The owner missed the first one. *A message that
    nobody closes comes again at the next start.*
13. **The second loader reads its script as slowly as before.** The new way takes 1.6 seconds longer than the old one, and reading
    faster could win back no more than that. *1.6 seconds at every start.*
14. **For the round only, the helper can stand still after waking** (`"silent"` in `/run/gs-sleep-test.json`), as after a wake that
    really failed. Without that it had already tidied up when Crust restarted the GameShell, and no message came. *None known.*
15. **Sleep on a TV and with a Bluetooth headset is not tried,** and the guide says so. *Somebody's picture or sound does not come back
    until the next start.*

## Found in the round (2026-12-25 and 26)

- The kernel lacked the clock's alarm file, and Sleep refused, cleanly. Now `CONFIG_RTC_INTF_SYSFS` is in, with a test.
- The start script inside `gs-base` was older than its source, because `os/build.sh uboot` had not run. The build refuses that now.
- The helper and the games' keypad search ended when the keypad went away at the moment it was looked at, as after every wake.
- At every wake the Wi-Fi driver writes a few lines about a bus that is down. Wi-Fi came back each time.
- Not Sleep's doing: `gs-launcher` takes 74 seconds to install on the GameShell, about ten steps of systemd of 5 seconds each. And
  Wi-Fi lost its address twice in one night while the GameShell was awake, before Sleep was on it.
- The first eight hours asleep ended after two with a start from scratch, 15 seconds before the clock would have woken it. Most
  likely the USB power was gone for a moment: the GameShell was moved about then and has no battery, the power chip noted that it
  was switched on by USB power, and Crust had left no sign of a fault. While asleep nothing in it restarts the GameShell by
  itself: Crust's watchdog only runs again from waking. The second eight hours, with a mark in the power chip to tell the two
  apart, passed without a restart. So the cause of the first is likely, not proven.
