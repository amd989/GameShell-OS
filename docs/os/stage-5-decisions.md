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
