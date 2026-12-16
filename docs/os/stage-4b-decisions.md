# Stage 4b part 1: decisions made while building

Choices the plan did not settle, or that differ from it, each with what it costs if it was wrong. The decisions made
before building are in the [plan](../superpowers/plans/2026-12-15-stage-4b-home-entries.md) and its
[design](../superpowers/specs/2026-12-15-stage-4b-home-entries-design.md).

## What the player notices

1. **GSPLauncher is something the player adds**, from 0.5's `games/GSP`, not something the card ships. Breakout,
   Defender and Invaders use the Phaser examples' graphics and sounds, whose license forbids passing them on; the
   launcher's music and font have no license; only GYATM is cleared. The design's own rule (left out when not free, like
   Mario and Pacman) applies. cog and cage, which run it, still ship. *A player without 0.5's GSP folder has no GSP
   games.*
2. **The keys** of the programs we build are their own defaults, changed in the build: A is the first action (jump in
   Cave Story and Hurrican, fire in OpenTyrian and Doom), B the second, X and Y the extras, SELECT the inventory or map,
   L and R (Lightkey only) the rare ones, START keeps Enter for menus. PICO-8, Planet-Busters and No.909 keep their own
   keys. A player's own key settings still win. *A key the owner wants elsewhere is set in that program's menu. A
   default changed in a later build reaches only a player who has not saved settings yet: Hurrican and TIC-80 save
   their keys at the first start. For OpenTyrian and Doom the keys are in a settings file of ours instead.*
3. Names "Cave Story" and "FreeDM" as the design writes them (0.5's files said CaveStory and freeDM); "PowerOFF" stays.
   *A label differs from 0.5's.*
4. Icons for OpenTyrian, FloppyBird, GSPLauncher and DinguxCommander are drawn new, in the ring of 0.5's Utils
   icon: the pictures in 0.5's menu download have no license. *They look different from 0.5's.*
5. The download offer of Cave Story and OpenTyrian appears only when the GAMES drive is there; otherwise the entry says
   the games part is missing. A download unpacks file by file over what is there, so a player's saves stay. *None.*
6. **OpenTyrian** starts on the whole screen without a scaler (a settings file copied into the player's home once): its
   own default, a 640x400 window, stayed black. In December it asks "Activate Christmas?"; that stays.
   *A player who wanted the 2x scaler sets it in OpenTyrian's setup.*
   Its menus know only Enter and Escape, so the build turns A into Enter, B into Escape and X/Y into its sidekick keys
   where it reads the keypad; its playing keys come with the same settings file (A fires, SELECT changes the fire mode),
   because saved keys win over its defaults (owner, 2026-12-16: its menus answered only SELECT and START). *START fires
   too, and B in the game opens its game menu instead of changing the fire mode.*
7. **Hurrican** reads no input during its loading screen (about 18 s). Holding MENU then ends it after 6 s with "did not
   react and was stopped"; at any other moment it ends at once. Left as is: that stop is the safety net for this.
   *6 s and that sentence, during that one screen.*
8. Cave Story's very first start after its download was black once and had to be stopped; five later starts, the same
   path included, were all right. No change. *A player may see it once and start it again.*
9. TIC-80 makes its cartridge folder `games/TIC-80` and runs there; without it, TIC-80 stopped at once. *None.*
10. **Bean is left out of Home** (owner, 2026-12-16: "maybe we keep it out"). It is a closed interpreter whose home
    page is gone; the scripts in 0.5's Menu repository have Windows line endings, which it refuses, and with those
    converted it asks for libraries by names only Debian's development packages give. Utils now holds DinguxCommander.
    *A player who used Bean on 0.5 no longer has it.*
11. DinguxCommander's disk information asks about `/data` rather than a device name, which is `mmcblk0` or `mmcblk1`
    depending on the card. *None.*

## Under the hood

12. **Updating from an older card**: the dpkg setting that keeps love's man page ships as a plain file, not a settings
    file, so it counts as soon as gs-base is unpacked; gs-update unpacks again a package whose own setup failed, before
    an update and once more after a failed one. An older card's first update still ends in "Run it again" (its old
    updater), the second finishes. *A player's edit to that dpkg file is overwritten by an update (it is ours, not meant
    for editing).*
13. Love's man page: man pages are left out of the image and of every card; love's setup needs its own, so gs-base keeps
    `/usr/share/man/man6/love*`. *Another Debian program with the same habit fails the same way, loudly, at the image
    build.*
14. **cage without a login session**: the launcher has none, so cage takes the screen and the keypad as they are
    (`LIBSEAT_BACKEND=noop`; cpi is in video, render and input), and programs inside cage choose their own SDL video
    driver. Before, every cage entry stayed black. *cage does no console switching; the launcher has already handed
    the screen over.*
15. gs-play puts `/usr/games` at the end of the PATH of everything it starts (systemd's PATH has none, and Chocolate
    Doom lives there). *None: it comes last, so it hides nothing.*
16. DinguxCommander passes the end on from the window on top to the ones below (a change in the build, checked by the
    build), so holding MENU with its menu open ends it. *A dialog that gets the end answers "no" before the program ends.*
17. Programs of Home run in a process group of their own, and holding MENU ends the group (cage and what runs in it);
    games keep their single-process handling. *None for games.*
18. Our folder entries (Indie Games, Utils) open as ours, merged with the player's folder of the same name, so a
    player's 0.5 entries stay. Entries in a folder look for their icon in that folder of the skin, as 0.5's skins keep
    them. *None.*
19. cage rows marked "x11" and "wayland" give the same command: Debian's cage starts Xwayland by itself when a program
    needs X. The field records which program needs X. *None seen: Planet-Busters runs.*
20. Cave Story starts through `gs-cavestory`: `nxextract` once in the player's folder, then NXEngine-evo's data folder is
    a link to it, so the download and 0.5's folder both work, and settings and saves stay with the game. NXEngine-evo
    is built portable (its own data next to the program). *A card where home cannot hold links (ext4 can).*
21. Hurrican writes a log where it starts, so it starts in the player's home and reads its data from
    `/usr/lib/gameshell/hurrican`; its PowerVR tool (an x86-64 program) is left out of the package. DinguxCommander's
    two panes open on `/data` and `/home/cpi`, as nothing sets PWD under the launcher. *A program starts in a folder the
    player does not expect.*
22. FloppyBird, NyanCat and 2048 go through RetroArch like the games (saves in `saves/<name>`); a missing core is
    refused before saves move. *None seen.*
23. The programs of Home are not kept on the card for re-installing from Settings, as the emulators are: they cannot be
    removed one by one (gs-apps depends on them). *About 20 MB less on the card; nothing lost.*
24. The C++ programs build with two jobs at a time: eight filled the 3 GB build machine of that time and the build
    crashed. The owner has since given it 8 GB. *Slower builds only.*
25. Two image checks written early were wrong when first run (LÖVE is `/usr/bin/love`; `freedm.wad` is FreeDM itself,
    free, allowed on the card) and were corrected. One file of ours held a byte in a Windows encoding (in a comment), now
    UTF-8; every other text file was checked. *None.*
26. How it was checked: the image checks for the programs ran once, when the image held all of them (Task 7), and the
    first device check of the five programs we build ran each in cage with `grim` for the picture. The cage check
    missed that the launcher has no login session (item 14), which the round from Home found. *None now.*
