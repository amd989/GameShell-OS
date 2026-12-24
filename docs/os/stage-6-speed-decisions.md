# Stage 6, part 2a: Speed. What was measured, and decisions made while building

The design is [2026-12-23-stage-6-speed-design.md](../superpowers/specs/2026-12-23-stage-6-speed-design.md). Each decision
says in italics what it costs if it was wrong.

**All numbers come from one GameShell, with a heatsink, on USB power, without a battery.** They say nothing certain about
another one.

## Measured (2026-12-23 and 24, kernel gs17)

| | 1008 MHz | 1200 MHz | 1400 MHz (1392) |
| --- | --- | --- | --- |
| Voltage | 1.2 V | 1.32 V | 1.4 V |
| Self-test | | passed, 57 °C at most | switched itself off after 2 seconds, at 54 °C |
| One busy core, 1 minute | | | no mistake, 53 °C at most |
| Four cores and the 3D chip busy, 30 minutes | | no mistake in 2625 rounds, 71 °C at most | not tried |
| Virtual Boy, 1500 pictures as fast as it can | 13.2 s | 11.3 s | |
| Super Nintendo, the same | 9.1 s | 7.7 s | |
| Game Boy Advance, the same | 19.1 s | 16.2 s | |
| Work for one picture, then a wait, 60 times a second | 11.7 ms | 8.0 ms | |

- With everything busy at 1200 MHz it reaches 70 °C after about ten minutes and stays there: 55 % of the time at 1200 MHz,
  1117 MHz on average.
- Slowing down was tried with limits that were 25 °C lower (`os/probes/cool_tree.py`). It begins as early as with gs16 (after
  2.0 and 1.5 seconds). It is soft with both: the temperature crept about 5 °C above the limit within 75 seconds.
- A freeze on purpose at 1200 MHz (`os/probes/freeze.py`): 19 seconds later the kernel started again by itself, at normal
  speed, and the menu asked.
- An update at 1200 MHz: normal speed one second after its start and before the first package, 1200 MHz again four seconds
  after the last one.
- In the menu it is as warm with the governor `performance` as with `ondemand` (49.4 and 48.2 °C, 49.7 and 48.3 °C).

## Decisions

1. **1400 MHz needs a battery.** The GameShell was off, not frozen, so no watchdog could start it again. One busy core at the
   same speed and voltage was fine, so power is the likely reason: USB is limited to 900 mA. Only one core was tried, and
   nobody has seen 1400 MHz pass with a battery. *Too strict for somebody with better power, or 1400 MHz fails with a
   battery as well: the self-test finds that, but the GameShell may switch off.*
2. **The governor is `performance`, not `ondemand`.** `ondemand` slowed the processor down in the pause after every picture
   of a game, and the way back up cost everything that 1200 MHz gains (11.9 ms for a picture's work). Runs without pauses did not
   show it; `os/probes/pulse.py` does. `ondemand` stays in the kernel, unused, until the kernel is changed for another
   reason. *A little more power used in the menu.*
3. **The limit is written, then the governor once more, then the limit is read.** A busy kernel applies a new limit later,
   and 1200 MHz was refused in 13 of 100 tries under load. *None.*
4. **The self-test uses threads,** one for each core, not processes. *None: each is held on its core.*
5. **A kernel that refuses to switch during the test counts as "Failed".** *The sentence says "makes mistakes", which is not
   quite right then.*
6. **No test in the first half minute after a start.** A freeze then would look like a kernel that does not start. *A short wait.*
7. **The question after a freeze waits for Home.** *It can come a little later.*
8. **The countdown stands still while it is too warm for the speed.** Only time at that speed counts, for at most twice as long.
   *Up to six minutes at 1400 MHz.*
9. **`gs-update check` may run at a raised speed;** what installs may not. *A list is fetched again.*
10. **The heat run was not repeated with `performance`,** because four busy cores get the highest speed from both. *None expected.*
11. **There was no second freeze, during a self-test.** Losing power at 1400 MHz showed what comes after it, the other freeze
    showed the watchdog. *Both together are covered by the tests on the PC only.*
12. **The texts in the nine other languages are machine translations.** *Some may read oddly.*
