# Stage 6, part 2b: picture effects for RetroArch, and putting its settings back

Status: approved by the owner on 2026-12-24, with the download of the seven files. "Owner" marks what they decided, "Call" what I decided.

## Why

D.E.O.T. V2 came with picture effects (shaders) and could repair RetroArch's settings. Whoever used that should find it
again. RetroArch has hundreds of settings, and one wrong one can make it unusable on this small screen.

## What it does

1. **Effects are there in RetroArch's own menu** (Owner: no page of our own for them). Shift+MENU in a game, Quick Menu,
   Shaders, Load Preset, `GameShell`. RetroArch hides Load Preset while "Video Shaders" is off, so our settings file has it on. "Save Preset" there keeps the choice for this game, this emulator or all of them.
2. **RetroArch's own filters are found.** Debian installs about sixty, but the menu looks into an empty folder.
3. **Settings, "Restore RetroArch settings".** Asks first, then RetroArch starts next time as on a new card.

## What it does not do

- **The game buttons stay as they are** (Owner): MENU quits, Shift+MENU opens RetroArch's menu. D.E.O.T.'s style is dropped
  from the plan.
- No effect is on by default. No new look for RetroArch's menu. Nothing for emulators outside RetroArch.
- Sleep is the next round, with a design of its own.

## The effects

From github.com/libretro/glsl-shaders, commit `69d34290a8bb300764b7fcf4171c820874c6e09a`, seven files, 29 KB together. They are kept in our
repository with their license lines, and listed with their origin. Each reads the picture once or twice per dot, which is
little work for the graphics chip.

| Name in the menu | File | For | License |
| --- | --- | --- | --- |
| Sharp | `interpolation/shaders/sharp-bilinear-simple.glsl` | everything: clearer edges, dots of even size | public domain |
| Game Boy Advance colors | `handheld/shaders/color/gba-color.glsl` | colors as on its screen | public domain |
| Game Boy Color colors | `handheld/shaders/color/gbc-color.glsl` | the same | public domain |
| LCD grid | `handheld/shaders/zfast_lcd.glsl` | handheld games | GPL 2 or later |
| LCD lines | `handheld/shaders/lcd1x.glsl` | handheld games | GPL 2 or later |
| Scanlines (TV) | `interpolation/shaders/sharp-bilinear-scanlines.glsl` | a TV | public domain |
| Old TV (TV) | `crt/shaders/zfast_crt.glsl` | a TV | GPL 2 or later |

The GameShell's screen has 240 lines, about as many as a Super Nintendo picture. There is no room for scanlines between them, so
the last two say "(TV)".

**Only what runs at full speed is shipped.** Each is measured on the GameShell at 1008 MHz with a Super Nintendo, a Game Boy and a Game Boy
Advance game, the two for a TV at the TV's size. One that costs pictures, or does not work on this chip, is left out,
and the owner is told.

**After measuring (2026-12-24):** LCD lines, Scanlines (TV) and Old TV (TV) are left out. Why is in
[stage-6-retroarch-decisions.md](../../os/stage-6-retroarch-decisions.md).

## How (Call)

- The effects are files in `gs-games`, in `/usr/share/gameshell/shaders`. The presets are our own two or three lines each.
- Before each start of RetroArch, `gsgames/settings.py` makes a link named `GameShell` in the player's
  `~/.config/retroarch/shaders`, and links named `RetroArch` in `filters/video` and `filters/audio`. Something else that
  already has this name stays untouched.
- No setting of an existing file is changed; there the guide says to switch "Video Shaders" on. The player's own effects can be put next to the links.

## Restore RetroArch settings (Call)

- A row in Settings, below "Retroarch cores manager".
- The question: "Put RetroArch's settings back to how they came? Your games and saves stay." Yes or B.
- It covers the settings file `retroarch.cfg` **and** the folder `config`. RetroArch keeps effects, buttons and emulator options that
  were saved for one game or emulator in there, so a broken picture would come back without it.
- Both are moved, not deleted, to `~/.config/retroarch/before/<date and time>`. The guide says how to take them back.
- Not touched: games, saves, save states, cheats, playlists, the player's own effects, Buttons Layout.
- If the power goes in the middle, the next start of RetroArch writes our settings, as it does today when the file is missing.

## Approaches

| Way | For | Against |
| --- | --- | --- |
| A short list in our Settings | Easy to find, easy to undo | One choice for all games; more work |
| **RetroArch's own menu** (chosen by the owner) | A choice for each game or emulator; little work; as on D.E.O.T. | Cramped menu |

For the folders, changing RetroArch's two settings instead of making links was considered. It would write into the player's settings file and
take their own folder out of the menu.

## Tests

- RetroArch itself, on the PC: it opens our folder through the link, and loads every preset without an error.
- Restore: both are moved, all the rest is the same byte for byte, twice in a row works, nothing there works.
- The row, the question and the sentences, in all ten languages.
- On the owner's GameShell: speed of each effect, a preset saved for one game and gone after Restore. For the two TV effects a TV has to be
  plugged in once.

## Risks

- An effect may look different on this chip than on a PC. Each is looked at in a picture of the real screen.
- RetroArch may refuse to follow links, or a filter may not find its parts through one. Tried first; if so, the settings are changed
  instead.
