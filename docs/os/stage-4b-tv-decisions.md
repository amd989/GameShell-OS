# Stage 4b part 2, the TV: decisions made while building

Choices made while building the TV part, each with what it costs if it was wrong. What was seen and measured is in the
[TV findings](stage-4b-tv-findings.md). The owner's aim: play on a bigger screen, games at 720p, the menu keeping its
pixel look.

## What the player notices

1. **HDMI sound is set aside** (owner, 2026-12-16: "Menu and games first"). The trial reached every part of the path
   without an error but no sound came out; it is kept in the workspace, not in the tree. *On a TV the sound still comes
   from the GameShell's own speaker or its headphone jack.*
   **Solved on 2026-12-22**, after build 5 (see the findings). A start on a TV plays there, also when the speaker was once
   chosen by hand; a speaker chosen on the TV stays until the next start. A Bluetooth headset comes before the TV. HDMI
   has a volume of its own, step 6 of 9 at first. *Without PipeWire, games still play from the speaker.*
2. **The wide pixel menu** (owner's choice, then "Looks good" on the monitor): on a TV the menu keeps the GameShell's
   240 lines and is as wide as the screen at that size, 426x240 on 16:9, shown 3 times by the display engine. Home shows
   four icons; bars and lists use the whole width. *A page drawn for 320 (About, the music player, the knobs and the
   others in the findings) stands in the middle with its own paper at the sides.*
3. **Sharp pixels in the display engine** (kernel patch 0008, gs15): every phase of the frontend's scaler takes the
   source pixel only. The monitor still smooths 720p onto its 1440p panel with its own scaler; nothing on the GameShell
   can change that. *Anything else shown through the frontend scaler is enlarged without blending too; today only the
   menu is.*
4. **Cave Story takes the size of the screen it starts on**: "1280x720" (427x240 drawn, 3 times) on a TV, 320x240 on
   the GameShell, also over its saved settings, which it writes, size included, at every save (the final review found
   that one save on a TV made it open at 1280x720 on the GameShell). *A size chosen in its Options lasts until the game
   ends.*
5. **Programs drawn at 320x240 inside cage fill a TV** (Planet-Busters, GSPLauncher, No.909, Love2D games): `gs-fit`
   sets the TV to 640x480 at scale 2 before they start, and LÖVE goes into cage on a TV. cage cannot centre a 4:3
   picture in 1280x720, so 640x480 it is. *A monitor that stretches 640x480 shows them wide (the owner's does; its
   aspect setting may keep 4:3). Left as it is (owner: "unless it's an easy fix I'm done with these").*
6. **GSPLauncher's list**: cog starts with `--allow-file-access-from-file-urls=true`, as 0.5's nwjs allowed, so its page
   can read `menu.json`. *A page opened in that cog may read the player's other files; cog runs only GSPLauncher.*
7. **GSPLauncher's MENU>EXIT does nothing**: the page calls `nw.App.closeAllWindows()`, which only nwjs has. Holding MENU
   for 3 seconds ends it, as any program. Not fixed: it would mean changing the player's GSP files or building a cog
   add-on. *A player who taps MENU at its list stays in it until they hold MENU.*
8. The owner's 0.5 programs, ROMs, saves, OP1 skin and music were copied to the owner's card from their backup, with
   nothing overwritten. None of them is in the tree. *None for other players.*

## Under the hood

9. **The menu on a display plane**: on a screen larger than 320x240 the launcher draws its picture at menu size and
   puts it on a plane the display engine enlarges (plane 41 on the owner's GameShell), over a black picture the size of
   the TV. Should the plane be refused, the processor enlarges it as before. *That fallback lags as 0.3.12 did.*
10. The menu width is `min(width // n, 240 * 16 // 9)` with `n` the whole times 320x240 fits: 426 on 1280x720. Pages
    say whether they are drawn wide (`Page.wide`); one that is not is drawn at 320 in the middle and the sides take the
    colour of its top left pixel. *A page whose top left pixel is not its paper shows odd sides.*
11. Kernel gs15 rather than gs14: a trial gs14 with the sound wiring ran on the owner's GameShell, and a device takes
    only a new revision. *None.*
12. `wlr-randr` (Debian) is a dependency of gs-apps, for `gs-fit`. `gs-fit` does nothing off a TV or when the screen
    cannot be changed, and runs the program either way. *One more small package on every card.*
13. Whether the GameShell is on a TV is read from `gs.video=hdmi` on the kernel command line (`GS_CMDLINE` for tests),
    which U-Boot sets when the cable is in at power on. *Plugging a TV in after power on is not seen until a restart.*
14. `grab.py` reads a plane by its id, so a picture of the menu on a TV can be taken. *None.*

## Left for later (final review, minor)

- A display plane refused after it was already showing would leave the last menu picture over the processor's one,
  and the black TV-size buffer is kept after such a fallback.
- On a 1024x768 screen the menu picture would be 341 wide, an odd width the frontend was never seen with.
- Cave Story asks for 1280x720 on any TV, also one whose best mode is smaller.
- An error while looking for a plane stops the launcher on a TV instead of falling back.
- `gs-fit` acts on every program in cage on a TV, also one that scales itself (PICO-8's cage fallback).
- Two comments in `display.py` are out of date (patch 0009 is 0008; the plane list holds overlays only).

## Not checked on the device

- Planet-Busters' sound on a TV: it writes to ALSA directly, which the checks do not see.
- Playing a GSP game itself, and the keys inside cage on a TV.
- The GameShell's own screen after the `gs-fit` change (covered by tests only).
