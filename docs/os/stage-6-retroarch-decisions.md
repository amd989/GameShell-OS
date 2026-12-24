# Stage 6, part 2b: RetroArch's effects and Restore. What was measured, and decisions made while building

The design is [2026-12-24-stage-6-retroarch-design.md](../superpowers/specs/2026-12-24-stage-6-retroarch-design.md). Each
decision says in italics what it costs if it was wrong.

## Measured (2026-12-24, one GameShell, kernel gs17, 1008 MHz, without a battery)

Pictures a second, with `os/probes/effects.py`. It takes two runs of different length, so that starting and stopping cancel
out; the numbers with a star are from one run of 900 pictures. Two runs of the same thing differ by up to about 1. RetroArch's
log proved for each run that the effect was used.

| On the GameShell's screen | Super Nintendo * | Game Boy Advance * | Game Boy | Game Boy, processor kept at 1008 MHz |
| --- | --- | --- | --- | --- |
| none | 58.5 | 58.5 | 59.1, 58.6 | 60.3 |
| Sharp | 58.6 | 58.7 | 57.8 * | 59.8 |
| Game Boy Advance colors | 58.8 | 58.7 | 57.2 | 59.8 |
| Game Boy Color colors | 59.1 | 58.4 | 57.4 * | 59.8 |
| LCD grid | 58.7 | 58.6 | 57.9 | 59.7 |
| LCD lines (left out) | 58.6 | 58.4 | 56.2 | |

| On a TV, 1280x720 | Super Nintendo | NES | Game Boy Advance | Game Boy |
| --- | --- | --- | --- | --- |
| none | 60.3, 60.0 | 59.5, 59.8 | 59.7 | 57.9 |
| Game Boy Advance colors | | 59.1 | 59.3 | |
| Game Boy Color colors | | | | 58.7 |
| Sharp | 42.5 | | | |
| LCD grid | | | 27.6 | |
| LCD lines (left out) | | | 28.6 | |
| Scanlines (left out) | 30.9 | | | |
| Old TV (left out) | 21.5 | | | |

- The sound never ran dry. 48 to 50 °C on the small screen, up to 57 °C on the TV.
- Cheaper presets were tried on the TV: the effect draws at two or three times the game's own size, and the chip enlarges
  that. Scanlines 55.6 (Super Nintendo) and 54.2 (NES), Old TV 46.4 and 48.5, Sharp 57.3 and 41.2.
- In RetroArch's menu: the links are followed, an effect saved for one game is back after a restart, a saved effect whose file is
  gone does not keep the game from starting, and a filter loads through its link.
- Restore moved `retroarch.cfg` and `config`. The 64 other files of saves, states and settings stayed the same.

## Decisions

- **LCD lines, Scanlines and Old TV are left out.** On a TV they halve the speed of a game. LCD lines is uneven on the small screen
  as well: with Game Boy games its pattern covers only the right part of the picture, because this chip calculates with few digits.
  *If wrong: people who want them can put them into `.config/retroarch/shaders`.*
- **Sharp and LCD grid stay, for the small screen.** The guide says that only the two for colors suit a TV.
  *If wrong: who saves one for all games and connects a TV has slow games until it is removed.*
- **The Game Boy game loses one or two pictures a second with an effect, and the effects stay.** The reason is the power saving: with the
  processor kept at 1008 MHz it is half a picture. The owner looked at it and found it good.
  *If wrong: a small stutter in the simplest games, only with an effect.*
- **LCD grid stays although it is a grid only with Game Boy Advance games.** With Game Boy games there are lines of uneven
  strength. The guide names the games it is for. *If wrong: one effect that disappoints.*
- **The row is called "Restore RetroArch".** "Restore RetroArch settings" was cut off in the title bar; the question names the settings.
  *If wrong: a name that is a little less clear.*
- **"Video Shaders" is on in our settings file.** RetroArch hides Load Preset while it is off. Files that players already have are not
  changed; the guide names the switch. *If wrong: they look for the effects once.*
