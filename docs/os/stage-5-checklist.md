# Stage 5 checklist: the first release

For the owner, on a card written from the GitHub-built image, about an hour. This is the whole 0.5 list (project design,
"Feature list, part 1"), checked once more on the image people will get. Each line was already seen on your GameShell
in an earlier stage; here it only has to work on a fresh card, so a quick look is enough. Lines marked *measured* are
checked over SSH by a script and are not asked of you.

Before: write the image with balenaEtcher or Raspberry Pi Imager, put `testing.txt` and your `ssh-key.txt` on
`GAMESHELL`, and copy some games, a BIOS file and music onto `GAMES` (or drop them later into `Add games here`).

## Start and Home

| | Yes / no |
| --- | --- |
| The logo shows from power-on until the menu; no text on the screen | |
| Home in 0.5's order: Settings, Retro Games, Indie Games, Warehouse, RetroArch, Cave Story, FreeDM, ChocoDM, PICO-8, TIC-80, Love2D, Utils, Reload UI, Music Player, TinyCloud, Power off | |
| Status bar: sound, Wi-Fi, battery and clock | |
| Shift+Start and Shift+Select change the volume | |
| Reload UI brings the menu back | |
| The Konami code on Home (up, up, down, down, left, left, right, right, A, B): the credits screen; any key goes back | |
| *measured:* the games part was made, the launcher runs, About shows the build number | |

## Retro Games

One game each, a minute with sound, MENU held to end it.

| Entry | Yes / no |
| --- | --- |
| MAME | |
| NESTOPIA | |
| SFC9X | |
| PocketSNES+ | |
| MGBA | |
| GPSP | |
| gpSP+ | |
| PicoDrive+ | |
| GGEAR | |
| Coleco (with `coleco.rom` in `bios`) | |
| LYNX | |
| mupen64+ | |
| Fuse | |
| UAE+ | |
| Pcsx+ | |
| In one list: a favourite, rescan, delete (it goes to `.Trash`), a subfolder, a game picture you added | |

## The other programs

| | Yes / no |
| --- | --- |
| RetroArch opens and closes | |
| Cave Story, FreeDM, ChocoDM (with your WAD), TIC-80, Love2D start | |
| PICO-8 (your zip dropped into `Add games here`): Splore opens, A and B work | |
| Indie Games: Planet-Busters, OpenTyrian, No.909, FloppyBird, NyanCat, 2048, Hurrican, GSPLauncher (those from your 0.5 card copied over) | |
| Utils: DinguxCommander copies and deletes a file | |
| Music Player: library, playlist, the spectrum; the music goes on while you move through the menus | |
| TinyCloud: address, name and key shown; the address opened in Windows shows games, music, bios, saves and skins; AirPlay plays from a phone | |
| Warehouse: open a house, preview, install, play, update and remove a game; add a warehouse by its address | |
| Add games here: a ROM dropped over the network lands in its system's folder and the menu says so | |

## Settings

| | Yes / no |
| --- | --- |
| Airplane mode | |
| Power options: the four profiles dim, turn the screen off and power off on time; the power light blinks with the screen off | |
| Wi-Fi: connect to a network | |
| Bluetooth: pair a headset, sound plays in it | |
| Volume (0.5: Sound volume) and Brightness | |
| Storage | |
| Time zone | |
| Language (0.5: Languages): Japanese, Korean, Simplified and Traditional Chinese, Spanish, French, German, Bulgarian, Russian, English | |
| Notifications | |
| RetroArch cores | |
| Update: with `testing.txt` it finds the second testing build; after promoting and removing the file, "up to date" | |
| Button Layout (0.5: Buttons layout): xbox and snes | |
| Themes (0.5: Skins): a 0.5 skin from `skins` | |
| Internet Connection (0.5: Gateway): Wi-Fi and USB | |
| About | |
| Power off | |
| On-screen keyboard (a Wi-Fi password, a warehouse address) | |

## Hardware

| | Yes / no |
| --- | --- |
| Screen, backlight, keypad, speaker | |
| Headphones mute the speaker; Sound's "Headphones" switch turns it off by hand | |
| HDMI: the menu and a game on a TV (sound over HDMI is not in this release) | |
| Network over USB: the PC finds 192.168.10.1 | |
| Power button: a short press shows SEE YOU and switches off; the next press starts it | |
| Battery level, charging and the low battery warning: *untested until there is a working battery* | |
| *measured:* temperature, memory, Wi-Fi, services, `apt-get update` against the testing suite without a warning | |

Not part of this release (design, part 1): the older AP6212 (A0) Wi-Fi module, which this GameShell does not have.
