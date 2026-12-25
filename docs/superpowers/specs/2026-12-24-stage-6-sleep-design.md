# Stage 6 part 2c: Sleep

Status: approved by the owner on 2026-12-24, with way A for starting and "Sleep everywhere" for the button.

## Intent

The owner, on what it is for: "sleep cause i want to stop playing, then awake to resume." So Sleep is a pause button for the whole
GameShell. One press in the middle of a game, and later one press to go on from the same spot.

## Goals

- A short press of the power button puts the GameShell to sleep from anywhere, in a game as well. Another short press wakes it.
- The game goes on where it was, with picture, sound and buttons, within a few seconds.
- Asleep it uses clearly less power than with a dark screen, so that it lasts a night on a battery.
- It reaches the cards people already have, through a normal update.
- If something about it fails, the GameShell still starts, and the power button still does something sensible.

## Non-goals

- Sleeping for days. At what we measured, a full battery is empty in less than a day.
- Keeping the game when the battery runs empty, by saving it to the card or in any other way.
- Going to sleep by itself. The four profiles in Power Options stay as they are, "Power OFF" after some minutes included.
- Waking by anything but the power button: not the keypad, not Wi-Fi, not plugging something in.
- Saving more power than deep sleep does now, for example by letting the memory chip rest too.

## Anti-goals (a failure even if it works)

- A card that does not start because of the update that brought Sleep.
- A GameShell that stays black after a press until somebody takes the battery out.
- A GameShell that goes back to sleep on the very press that woke it.
- Someone who thinks it is switched off, when it is asleep and emptying its battery.

## Constraints

- The project's rules: Debian 13 armhf, versions raised with every change, tests first, no em dashes, signed commits. Nothing is
  pushed or released without the owner's word.
- The owner's GameShell has no battery. What happens on a battery can be tested here only with made-up readings.
- Everything measured so far comes from that one GameShell.

## What is known

A throwaway trial on the owner's GameShell, 2026-12-24. Nothing of it is left on the card. Its files are on the owner's computer, in the
git-ignored folder `.superpowers/sdd/2026-12-24-deep-sleep-trial`; `build-uboot.sh`, `build-crust.sh` and `progress.md` there are the
recipe and its history.

| State | At 5.1 V | Power |
| --- | --- | --- |
| Awake, at the menu | 0.17 to 0.20 A | 0.9 to 1.0 W |
| Light sleep | 0.08 A | 0.4 W |
| Deep sleep | 0.05 A | 0.26 W |

- The owner read these from a meter on the 5 V supply, with the small screen and no battery. The meter shows steps of 0.01 A. That
  0.08 A was light sleep follows from the log; it was not noted at the time.
- A 1200 mAh battery holds about 4.4 Wh, so deep sleep would empty it in very roughly 17 hours. That is a calculation, not a test.
- Switching the Wi-Fi and Bluetooth chip off as well made no difference that the meter shows. It stays powered, so Wi-Fi is back quickly.
- **Deep sleep woke 29 times out of 29** with the recipe below, once after an hour, three times by the power button, on the TV and
  on the small screen, and with the kernel we already ship (gs17).
- **Inside running games:** an arcade game in RetroArch, FreeDM, an N64 game and a LÖVE game each went on with the same process. The
  picture moved, sound ran again wherever there had been sound, and each game had found the keypad again.
- The keypad is a USB keyboard. It drops off while asleep and is back about 1.5 seconds after waking.
- **A fault in ours:** the watcher in `gs-play` that ends a game when MENU is held keeps the old keypad and gives up. After waking,
  holding MENU does nothing.
- Wi-Fi stumbled once, after 15 minutes asleep, and came back by itself.
- After 12 minutes of light sleep systemd took the menu for frozen and restarted it. After an hour of deep sleep it did not.
- Starting takes longer when a second boot loader is loaded from a file: 47 seconds instead of 42 for a restart, timed once each.

**Why the start-up software has to change.** The kernel can only ask for deep sleep. Someone has to carry it out while the processor is
off. On this chip that is a small helper processor, which needs a program of its own: Crust, a free one made for these chips. The boot
loader has to load it and pass the kernel's request on. The one on the cards does neither.

**The recipe that works:**

- U-Boot 2026.07 with Samuel Holland's patches that pass sleep requests on to Crust ("Delegate PSCI to SCPI", in Armbian's newer
  form), and with the message area at this chip's address, 0x53e00.
- Three changes of ours to it: the instruction cache is on while a core switches off, the first core returns through a small signed
  start block at 0x47c00, and a core that is switched off waits for good.
- Crust at commit 499a362645, loaded to 0x50000, without its reset of the processor block and with its serial port off, because that
  uses the card's pins. With that reset the first core hangs at its first read of the main memory. Why is not known, only that every
  wake without the reset has worked.
- `clk_ignore_unused` on the kernel's command line, or the kernel switches off a clock that Crust needs.

All 29 wakes were with builds that also wrote notes for finding faults. The clean build has to prove itself again.

**Not known yet:** whether a person hears the sound and can play on after waking, a Bluetooth headset, a whole night, a battery, a raised
speed, shutting down properly from the new start, and any other GameShell.

## Approaches

How the changed boot loader gets onto the cards:

- **A. Start it from a file** (chosen by the owner). The boot loader on the card stays untouched. It loads the new one from a file on
  the card's first part, which a normal update can replace. If that fails, the old way of starting is still there. Its price: about
  5 seconds at every start.
- B. Write it over the one on the card. No extra time, but if the power fails at that moment the card no longer starts, and only a
  computer can repair it.
- C. Light sleep, which needs no new boot loader. It uses more power, and it would need a cure for the restarted menu.

What a short press of the power button does:

- **Sleep everywhere** (chosen by the owner). One simple rule. Its price: someone used to 0.5 may put the GameShell away asleep and
  believe that it is off.
- Sleep in games and shut down in the menu: one button with two meanings.
- Shut down unless the player changes a setting, as the first design had it. In a game the button is the only way to sleep, so Sleep
  would not do what it is for until somebody finds the setting. The first design is corrected.

## What the player sees

- **A short press** sleeps: the screen goes dark and the sound stops. **The green light stays on**, so that asleep does not look like
  off. **Another short press** wakes it, and the game or menu is back as it was.
- **Shutting down** is in the menu, under Power OFF. Holding the button for about 10 seconds still cuts the power, as today.
- **Sleep in Home**, just before Power OFF, and on the Power OFF page:

```
Confirm Power OFF?
  Y Sleep    X Reboot    B Cancel    A Shutdown
```

- **Settings > Power Button**, below Power Options:

```
Power Button
  Sleep               ✓
  Shut down
```

- **Once after the update** the menu says: "The power button now puts the GameShell to sleep. To switch it off, choose Power OFF
  in the menu. You can change this in Settings, Power Button." A newly written card says it too, at its first start.
- **It will not sleep** while an update is being installed or while Speed tests itself. In the menu it says why. In a game the green light
  blinks quickly for 2 seconds. It does not go to sleep later by itself.
- **With 5 percent or less** and no charger it does not go to sleep, because the paused game would soon be lost. In the menu it says
  "The battery is nearly empty. Save your game or charge." In a game the light already blinks quickly by then.
- **Low battery while asleep:** at 5 percent it shuts down properly. The game that was paused is lost, what it had saved is not. The
  next start says: "The battery was nearly empty, so the GameShell switched itself off while asleep."
- **If waking fails**, it restarts by itself within about half a minute, and the menu says: "The GameShell did not wake up properly
  and restarted." After two of those in a row the power button shuts down again, and a message says so. Choosing Sleep in Settings
  tries again. Power that is cut while it sleeps is not a failed wake: it starts normally and says nothing.
- **If deep sleep is not there**, because the GameShell started the old way, the button shuts down. Sleep in Home and on the
  Power OFF page say "Sleep is not available. See Settings, Power Button." There the row reads "Sleep (needs a restart)". Choosing it
  gives the new start another chance and asks "Restart now?"; with B it comes with the next start. Light sleep is never used in
  its place.
- SSH connections, downloads and copying over the network stop while it sleeps, as if Wi-Fi had gone. The guide says so.

All new texts come in the ten languages of the menu.

## How it works (my calls)

**Starting.** Three files on the first part of the card, in a folder `sleep`: the new boot loader, Crust, and the start block. The
start script runs twice. In the first pass, in the old boot loader, it starts the new one from its file. In the second it loads Crust,
compares what it wrote, starts it, and then goes on to the kernel as today. If a file is missing or does not compare, it starts the old way.

**The way back.** Before the first pass hands over, it leaves a mark on the card and starts the chip's watchdog. The second pass stops the
watchdog just before it starts the kernel. A new boot loader that hangs is therefore restarted within about 16 seconds, without the
player doing anything. The running system removes the mark. The rules are those for a new kernel:

- With two marks in a row the GameShell starts the old way.
- A set of files that has started well before gets another chance at the next start: it may just have lost its power twice. A set that never
  has stays off until an update brings another one, or the player chooses Sleep in Settings.
- A failed start counts against the boot loader first. Only starts without it count against the kernel. If the kernel turns out to
  be the bad one, the boot loader's marks are removed.

The three files are replaced like a kernel: all of them complete on the card first, then one rename. A power cut at any moment leaves
either the old set or the new one. The start script is replaced the way it is today.

New cards start the same way. One way of starting for everybody is worth more than 5 seconds on new cards only. The builder looks for
time to win back, for example in the pauses of the two boot loaders.

**Crust** is built in our own build from the pinned source, without what the trial added for finding faults. One thing stays: if
the system does not report within 25 seconds of waking (by Crust's own clock, which is slow: measured, about 36), Crust restarts the GameShell. It first leaves a sign in a register of the clock
chip that survives the restart. Only that sign makes a failed wake; the note on the card alone does not.

**The power button.** While Sleep is chosen and possible, our helper (`gs-helper`) takes over the button through systemd's own lock for it
(`handle-power-key`). If the helper is gone, so is the lock, and systemd shuts down on a press, as today. A press within 2 seconds of
waking does nothing, because that is the press that woke it.

**Going to sleep,** done by the helper for the button and the menu alike:

1. Refuse during an update or a speed test, and at 5 percent or less without a charger.
2. Stop the game, the menu, the music and the sound where they are, so that they stay stopped until the button is pressed.
3. Go back to normal speed, if a raised one is on.
4. Write everything to the card, and a note that it is going to sleep.
5. If there is a battery, set the clock to wake it in 30 minutes. That is also done on the charger, which may be unplugged meanwhile.
6. Ask the kernel for deep sleep.

**Waking by the button.** The helper reports to Crust, removes the note, brings the raised speed back, lets everything run again, and
tells the menu, so that its times for dimming and switching off start again. If the kernel refuses to sleep, the same steps are taken and
the menu says so.

**Waking by the clock, to look at the battery.** The screen stays dark and everything stays stopped, so a game does not play on unseen.
systemd must not take the stopped menu for frozen. With more than 5 percent, or on the charger, the GameShell sleeps on. Otherwise the
game runs again just to be ended properly, and the GameShell shuts down. Asleep it uses about 3 percent in 30 minutes, so it cannot pass
from above 5 to empty unnoticed. A press during those few seconds wakes it for good.

**What may wake it** is the power button and that clock, nothing else. The USB port is taken off the list.

**The green light** needs one line in the board's tree (`retain-state-suspended`), so the kernel package gets a new version. What the light
costs asleep is measured.

**Holding MENU after waking:** the watcher in `gs-play` looks for the keypad again when it is gone, for as long as the game runs.

**Also:** `gs-check` and About say whether this start can sleep deeply. The guide gets a page on Sleep with our measurements, marked as
those of one GameShell. Licences and sources of Crust and of our changes to U-Boot are listed with the others. The first design's part
about Sleep is corrected.

## Checking it

**Without a device:** the start script in the sandbox boot loader, with each file missing or damaged and with power cuts at every step;
the marks; the helper's order of steps, its refusals, the press after waking, two failed wakes, power cut while asleep, and the battery
with made-up readings, a charger unplugged while asleep included; the MENU watcher with a keypad that goes and comes back; the pages and
messages.

**On the owner's GameShell**, in this order. Each step has to pass before the next.

0. Before anything else is built: the clean boot loader and Crust, from files in the repository, sleep and wake ten times.
1. Ten starts with the new boot loader: all reach the menu, and the time is noted against ten starts the old way. Restarting and
   shutting down work from it.
2. The way back: a boot loader that hangs, a damaged Crust and a missing file each still end in the menu, without a hand on the power.
3. 100 short sleeps in a row at the menu, all woken by the clock, with everything working afterwards. Then a game that is running
   sleeps through several wakes by the clock and has not moved on.
4. Sleeping in a game of each kind we ship: RetroArch, SDL, 3D, LÖVE, the programs of Home. MENU held after waking ends the game.
5. Eight hours asleep, woken by the button. The power it uses and the light's share, read from the owner's meter.
6. A wake that is made to fail: it restarts by itself and says so. Twice in a row: the button shuts down. The power is pulled while it
   sleeps: it starts normally and says nothing.
7. At 1200 MHz: it sleeps at normal speed and has 1200 again afterwards.
8. On the TV, and with a Bluetooth headset.
9. The owner plays: sleeps in the middle of a game, wakes it, hears the sound and plays on.

**If one wake in step 0 or 3 fails**, it is not released until the cause is known.

It goes out as a pre-release first. The notes ask people with a battery to tell how long it lasts asleep, and whether it shuts down
properly at 5 percent. Public when the owner says so.

## What is left to the builder

- Which package carries the three files, and the names of the marks.
- How the helper reports to Crust, and what happens if the helper itself is being restarted at that moment.
- How a wake by the clock is told from a wake by the button, and how programs are kept stopped meanwhile.
- How a failed wake is forced for step 6.
- The icon for Sleep in Home, and the final wording within the length the screen allows.
