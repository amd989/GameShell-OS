# Stage 6 part 2a: the Speed setting

Status: approved by the owner on 2026-12-23. The owner chose one switch for the whole system, and added with the approval that
their GameShell has a heatsink, so what it shows cannot be carried over to others, and that everybody has to be told so.

Part 2 of stage 6 ("settings for everyone") is split. This is its first piece, built and released by itself. Sleep, button
style, battery percentage, "Restore RetroArch settings" and shaders follow in a design of their own.

## Intent

D.E.O.T. V2 let people run the processor faster than normal, and the owner asked for it. Some systems need it: Virtual Boy
games reach 40 to 42 of their 50 pictures a second at 1008 MHz. D.E.O.T. needed another kernel and a restart for each change, and did
not check whether a GameShell could take the speed. This one switches at once, checks first, and finds its own way back.

## Goals

- One setting, for everything that runs: 1008 MHz (normal), 1200 MHz or 1400 MHz. It works at once, without a restart.
- Off by default. Someone who never opens the page has the same speeds and voltages as today.
- A GameShell that cannot take a speed finds out in a test, not in the middle of a game.
- After a freeze the GameShell starts at normal speed and says why. In most cases it also restarts by itself.
- Whoever turns it on has read that this is overclocking, with the risks it has on any device, and at their own risk.

## Non-goals

- A speed for each system or game. The owner chose against it.
- Speeds above 1400 MHz, speeds the player types in, or voltages the player can change.
- A faster graphics chip or faster memory.
- A promise that a speed works because it worked on the owner's GameShell. Each one has its own chip, and most have no heatsink.
- Promises about battery life. The owner's GameShell has no working battery, so it cannot be measured.

## Anti-goals (a failure even if it works)

- A GameShell that does not start because of this setting.
- Damaged saves or a damaged card because of a speed that the page called fine without testing it.
- Temperature control that is switched off, or a GameShell that gets hotter than today at normal speed.
- A raised speed or voltage that nobody asked for, not even for a moment.

## Constraints

- The project's rules: Debian 13 armhf, versions raised with every change, tests first, no em dashes, signed commits. Nothing is
  pushed or released without the owner's word.
- It needs a new kernel build (gs17). It is run on the owner's GameShell before any release.
- Speeds above normal are tried on the owner's GameShell only when the owner knows and is there.

## What is known

| Speed | Voltage | Where the numbers come from |
| --- | --- | --- |
| 1008 MHz | 1.2 V | the kernel's table for this chip, used today |
| 1104 and 1200 MHz | 1.32 V | the same kernel, for two other boards: Banana Pi M2M (R16) and Sinlinx SinA33 (A33) |
| 1296 and 1392 MHz | 1.4 V | our choice; see below |

- The A33 data sheet recommends 0.9 to 1.4 V for the processor and gives 1.5 V as the absolute maximum
  ([data sheets](https://github.com/allwinner-zh/documents/tree/master/A33)). The R16 is treated as the same chip, as the kernel does.
- So 1200 MHz is well inside that range. 1400 MHz is at its upper edge, and with less voltage than Allwinner's own tablet
  files gave to 1344 MHz (1.46 V, [kernel mailing list](https://lists.infradead.org/pipermail/linux-arm-kernel/2016-December/473967.html)).
  Whether it works depends on the single chip.
- **"1400" is 1392 MHz.** The processor's clock is made in steps and has none at 1400.
- One GameShell owner measured, without a fan and in short runs: 54 °C at 1.0 GHz, 59 °C at 1.2, 67 °C at 1.4. After two minutes at
  1.4 GHz it reached 75 °C and slowed itself down. At 1.45 GHz it kept running but printed corrupted messages
  ([forum](https://forum.clockworkpi.com/t/1-2ghz-and-beyond/5253)). That is why a test must look at results, not only
  at whether the device is still alive.
- Ours at normal speed: 59 °C after ten minutes on four cores, 63 °C with the graphics chip busy as well. The kernel slows the
  processor from 75 °C on. The owner's GameShell has a heatsink now. By the dates of its files it came after these two
  measurements, but that is not certain.

The first design said that the kernel lists nothing above 1008 MHz for this chip. That was wrong, and is corrected there.

## Approaches

- **A. One switch for the whole system** (chosen by the owner), through the kernel's own "boost" switch. No restart, and the processor
  still slows down when there is little to do. Its price: a game that does not need the speed may use it.
- B. A speed for each system: less heat, but more to set and to test.
- C. D.E.O.T.'s way, a boot file for each speed: a restart for each change, and a speed the device cannot take keeps it from
  starting.

## What the player sees

**Settings > Speed**, below "Power Options":

```
Speed
  1008 MHz (normal)            ✓
  1200 MHz            Not tested
  1400 MHz            Not tested
```

- **A on a speed that is not tested** warns, explains and asks: "Overclocking, at your own risk. 1200 MHz is warmer and uses more
  battery. It can crash games, lose a save or wear the chip out sooner. The GameShell tests itself first, for 1 minute, and may
  freeze and restart. Go on?" The time is 1 minute for 1200 MHz and 3 minutes for 1400 MHz,
  because heat needs longer to build up and that is where 1400 MHz fails. For 1400 MHz the text adds: "Not every GameShell can do this."
- **During the test** the page counts down and shows the temperature. B stops it, and nothing changes.
- **Passed:** the speed is on at once and has the tick.
- **Failed:** "This GameShell makes mistakes at 1400 MHz. It stays at the speed it had." The row says "Failed". A tests again.
- **A on a speed that has passed** switches to it at once, without a question. The same goes for normal.
- **After a freeze during the test:** the GameShell restarts, the row says "Failed" and a message says so. A speed that was in use
  before the test, and had passed its own, comes back by itself.
- **After a freeze later:** the GameShell restarts and stays at normal speed. The menu asks once: "The GameShell was not switched off
  properly while it ran at 1200 MHz. It is at normal speed now. Use 1200 MHz again?" B means normal from now on.
- Pulling the power looks the same as a freeze, so the question comes then too. The guide says so.
- When the older kernel is running (`kernel=prev`), the page has only the normal row and says that this kernel has no other speeds.

After every start it takes about 40 seconds until a chosen speed is on, so a game started right away begins at normal speed. About
shows the highest speed allowed at the moment, as today: 1200 or 1392, or less while the GameShell is slowing down from heat.

A test that passes is not proof. The guide says so, and advises going back to normal if games crash or behave oddly. It repeats
the warning, says that our own measurements come from one GameShell with a heatsink, and asks people without one to tell how it went.

## How it works (my calls)

**Kernel (gs17).** The board's tree gets four more operating points, all marked `turbo-mode`: 1104 and 1200 MHz at 1.32 V, 1296
and 1392 MHz at 1.4 V. The two in between are steps for slowing down. The kernel does not use such points until `boost` is
switched on, so each start is at normal speed whatever our software does. The voltage regulator's limit stays at
1.4 V. The TV's tree includes the board's, so it has them too. Two governors are added, `powersave` and `ondemand`.

**Switching.** The helper does it, as root, in this order:

1. Hold the processor at its slowest speed (governor `powersave`).
2. Switch `boost` on or off.
3. Write the wanted speed to `scaling_max_freq`, and check that the limit is not above it. It may be below, when it is warm.
   A busy kernel applies the limit later; writing the governor again makes it do so at once.
4. Choose the governor: `performance` for a raised speed, `schedutil` as today for normal speed.

Without step 1 the processor could run at 1392 MHz for a moment when 1200 is chosen, because switching `boost` on sets the limit to the
highest speed there is. If any step fails, everything goes back to normal speed.

`schedutil` cannot be kept for a raised speed: it calculates from the highest speed known when the kernel started,
1008 MHz, and never asks for more. A kernel patch would keep `schedutil`, but would have to be carried along with every new
kernel. `performance` stays at the highest speed that is allowed, also when heat lowers that. The first plan was `ondemand`,
which slows down when there is little to do. On the GameShell that cost everything 1200 MHz gains, because a game waits for a
moment after every picture (see the decisions). The menu was no warmer with `performance`.

**Which speeds there are** is read from `scaling_boost_frequencies`. The `boost` file alone says nothing: today's kernel has it as well.

**When it is raised.** Only when the kernel has been noted as good (`gs-boot-ok`, 20 seconds after the system is up) and the
launcher is connected. A freeze before that note would look like a kernel that does not start, and the boot script would fall back to
the older one.

**Back to normal by itself:**

- while `gs-update` changes anything: updates, extras and emulators, whether started from the menu or over SSH. `gs-update` itself
  asks the helper for normal speed and waits for the answer before it writes. Without an answer it switches `boost` off itself.
  When it ends, however it ends, the chosen speed returns. `apt` used by hand is not covered, and the guide says so.
- when the helper ends in an orderly way, which includes every proper shutdown.

**Knowing that it went wrong.** Before raising the speed, the helper writes down the speed, whether it is a test, and the number of this
boot, and makes sure it is on the card. It removes the note when the speed is normal again. A note from another boot
means the last run ended badly. A note from this boot means that only the helper was restarted: it goes on, or ends the test if there was one.

**Restarting after a freeze.** The chip has a watchdog that restarts it when nobody answers for up to 16 seconds. It is on
only during a test and at a raised speed, and systemd answers it. A freeze that leaves systemd running is not caught; holding
the power button works as always.

**The test.** The same sums with known results, on all four cores, first once at normal speed and then again and again at the speed
under test. They cover whole numbers, floating point, NEON and memory, with short pauses in between, because the jump
from idle to full load is hard on the voltage. One different result, or a program that ends, is a failure.

It also reads the processor's real clock all the time. Only time spent at the speed under test counts towards the 1 or 3
minutes. If the GameShell is too warm to get there in twice that time, the test ends with "Too warm to finish the test at 1400 MHz.
Let it cool down and try again, or use a lower speed", which is neither passed nor failed. Without a heatsink that may be how
1400 MHz always ends: a GameShell that cannot hold the speed for half of the time would gain little from it.

A freeze must not catch anything half written. So the test first makes sure that everything is on the card, and writes nothing itself. It
does not start while `gs-update` runs, while added games are being unpacked, while Warehouse downloads, or while TinyCloud
is on: the page then says what to
wait for or switch off. None of these can start during the test. Files copied over SSH are not covered. If the launcher goes away, the test stops.

**What is remembered** in the helper's state file: the chosen speed, and which speeds passed or failed, together with the chip's
serial number (`/proc/device-tree/serial-number`, from U-Boot; the kernel's own view of it reads as zeros here).
In another GameShell the card starts at normal and tests again. It is also forgotten when we change a voltage or speed in the table.

**Temperature control** always stays on. The kernel counts the new speeds as steps of slowing down, so without a change the first four
steps would do nothing at normal speed and the slowing would set in later than today. Two rules in the tree prevent that:

- From 70 °C, new: only the four new steps, down to 1008 MHz. This does nothing at normal speed.
- From 75 °C, as today: the slowing counts from 1008 MHz downwards, so at normal speed it works as it does now.

A raised speed therefore gives way a little earlier than normal speed does, and only falls below 1008 MHz where today's kernel does too.

**Other places:** `gs-check` compares the kernel's highest speed with 1008 MHz. That number stays at 1392 after `boost` was
on once, so `gs-check` looks at the limit in use and the chosen speed instead. `os/probes/heat.py` learns to test at a given speed.

## Checking it

What the owner's GameShell can show for everybody: that switching, slowing down, the test and the way back from a freeze work.
What it cannot show: how warm another one gets, and whether another chip takes a speed. For those, each GameShell has its own
self-test and the temperature control, and neither relies on our numbers. So the temperature control is also tried at raised
speeds with the lowered test trees, where the heatsink does not hide it.

- Tests for switching (order, failures half-way), the notes after a freeze, a helper restart, another chip, the older kernel, updates during
  a raised speed, a test that never reaches its speed, the page and its messages.
- On the owner's GameShell, with the owner there, in this order. Each step has to pass before the next.
  1. gs17 at normal speed: starts, same speeds and voltages as gs16, the heat test as before. This GameShell never reaches 75 °C at
     normal speed, so slowing down is compared with test trees for gs16 and gs17 in which each temperature is 25 °C lower. These trees are
     not released. gs17 may begin to slow down at most one sensor reading later than gs16.
  2. The temperature control at 1200 and 1400 MHz, with gs17's test tree: the speed falls to 1008 MHz and no lower between the two
     lowered limits, and below 1008 MHz above the second. The self-test at 1400 MHz ends with a result, "Too warm" included.
  3. 1200 MHz: the self-test, then 30 minutes with four cores and the graphics chip busy, then games.
  4. 1400 MHz: the same, but for an hour. It must also be faster than 1200 MHz over that hour, after slowing down from heat.
  5. A real freeze or a forced one: it restarts, comes up at normal speed and asks.
- In steps 3 and 4 the real clock is recorded, to prove that the speed was reached.
- No wrong result is allowed in steps 3 and 4, and the temperature must stay at or below 95 °C.
- **If 1400 MHz fails on the owner's GameShell, the owner decides** whether it is left out or stays with its warning.
- This GameShell runs from USB alone, limited to 900 mA, and higher speeds need more power. If it fails, the supply is looked
  at before the chip is blamed.
- Measured and put into the guide: Virtual Boy and two other slow systems at each speed, and the temperatures, marked as those of
  one GameShell with a heatsink.
- It goes out as a pre-release first, public when the owner says so.

## What is left to the builder

- The final wording of the messages, within the length the screen allows.
- Which programs or libraries do the sums. Debian packages are fine if they are small; `cpufreq-ljt-stress-test` from the
  linux-sunxi project is worth a look as an example.
- How `gs-update` and the helper talk to each other, as long as nothing is written before the speed is normal.
- How the helper finds out that the kernel has been noted as good, and how it switches the watchdog on and off.
- How a freeze is forced for step 5.
