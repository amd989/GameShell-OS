# Stage 5, the first release: decisions made while building

Choices made while building the first release, each with what it costs if it was wrong. The design is
[2026-12-21-stage-5-first-release-design.md](../superpowers/specs/2026-12-21-stage-5-first-release-design.md).

## Ready to be public

1. **The device tree's license line stands: `(GPL-2.0+ OR MIT)`.** Its parts come from PSPExp's tree (the same SPDX
   line; the repository is MIT) and from ClockworkPi's 5.15 tree (Code/Kernel/v0.6/515_dts.patch), whose header offers
   GPL-2.0+ or the MIT permission text, the boilerplate the kernel itself writes as `(GPL-2.0+ OR MIT)`. The MIT terms
   ask that the copyright notice stays, and ours had dropped it: `Copyright (c) 2018 Clockwork` is back in
   `sun8i-r16-clockworkpi-cpi3.dts`. The HDMI tree is ours, drawn from the schematic. *If ClockworkPi meant something
   else by "the X11 license", the GPL-2.0+ half still covers every use.*
2. **The current documents already name none of the owner's own games**: the speed tables say "A, Super Nintendo" and
   so on, as stage 1 asked. Mario and Pacman in them are GSPLauncher's bundled web examples, Doom the free engines
   (Chocolate Doom, FreeDM). Older commits still name the timed games (owner, 2026-12-21: "Keep my email", the history
   stays as it is). *None.*
3. **`.md` is not refused as a game ending** by `check-public.sh`: it is every document here; Mega Drive games also
   come as `.gen` and `.smd`, which are refused. *A Mega Drive game named `.md` would get through the check.*

## The checklist

4. **The Konami code screen was there all along**: stage 3 built it (`CODE` and `Credits` in `app.py`, tested in
   `test_launcher_pages.py`), showing who made the old and the new launcher, where 0.5 showed ClockworkPi's "created by"
   picture. A search under the wrong name had reported it missing; the checklist asks for it. The owner keeps ours
   (2026-12-22: "Keep ours"). *None.*

## Found in the card test

5. **TinyCloud shares `bios`, `saves` and `skins` too, and its page shows the address alone** (`\\192.168.1.20`), so
   that whoever opens it in Windows sees every folder (owner, 2026-12-22). 0.5 shared `games` and `music` and named
   both. Not the system: a file changed there can keep the GameShell from starting. Every card gets an empty `skins`.
   *Someone who types `\\address\games` by habit still gets there; someone with the key can now also delete saves.*

6. **Settings has clearer English names** (owner, 2026-12-22). 0.5's names, such as "BackLight Brightness", "Setting
   List" and "Retroarch cores manager", stay the keys in `langs/`, so the other nine languages show what they showed.
   Only `00_English.ini` says something else, and each page is now called what the list calls it. "Network gateway
   switch" became "Internet Connection". *Someone following a 0.5 guide has to look for the new name.*

7. **A short round on the device instead of the whole checklist** before build 5 was made public: every line had been
   seen in an earlier stage. *A fault of a single emulator that shows only on a fresh card is missed.*

## Building and publishing

8. **A part is rebuilt only when its version changes** (`plan.py`): the package server refuses other contents under a
   version it has. *A change without a new version reaches no GameShell.*
9. **GameShell's packages are published by the shared publisher as it is**, where one that cannot be added stops the
   run. The check before each release finds such a clash first. *If it misses one, the owner's other projects wait too.*
10. **The workflows were not checked with actionlint**, which would have been one more download. *A mistake in one shows
    only when it runs; the first two runs showed some.*
11. **The checklist's test compares only the names in Home, Indie Games, Settings and Retro Games** with the design.
    *The lines on hardware and the rest are kept complete by hand.*
12. **Our changes to U-Boot are published as source too**, and whole folders rather than patches alone. *None.*

The versions raised, the service left as it was, the names of folders in the publisher and the order of going public
cost nothing if wrong and are not listed one by one.

## Left for later

None of these keeps a GameShell from working.

- `check-public.sh` does not refuse some game endings: `.sms .zip .7z .pce .adf .tzx .tap .z80 .dsk .a26 .ws .ngp .fds`.
- If telling packages.alejandro.md fails, the build cannot simply be run again: its release exists already.
- The build started by hand on another branch makes a release that the next one on `main` reuses.
- `promote.yml` does not leave out drafts, and promoting a build older than the public one gives empty notes.
- The notes leave out changes written as `feat(part)!:`.
- Build numbers start again at 1 if the workflow is ever made anew.
- Windows can hide that a file is called `testing.txt.txt`, which does nothing.
- Every job of the build may write to the repository; only the last one needs to.
- The publisher's weekly check looks at the last 20 releases; with more testing builds than that it misses the public one.
- GitHub warns that `actions/...@v4` use an old Node.
- Cloudflare's rule for how long it keeps a "not found" is not looked into; see the [findings](stage-5-findings.md).
