# GameShell OS: the guide

For someone with a ClockworkPi GameShell who knows ClockworkOS 0.5. GameShell OS does what 0.5 does, on Debian 13 and
Linux 6.18, and gets updates from Settings, Update.

## Write the card

1. Download `gameshell-os.img.xz` from the [latest release](https://github.com/amd989/GameShell-OS/releases/latest).
   Builds marked "Pre-release" are testing builds nobody has tried yet; take the latest one that is not.
2. Keep what you want from your 0.5 card first: your games, saves and, for Bluetooth, the file
   `/lib/firmware/brcm/bcm43438a1.hcd` (see [Bluetooth](#bluetooth)).
3. Write the image to a card of 8 GB or more with balenaEtcher or Raspberry Pi Imager. Everything on the card is
   replaced.
4. If Windows offers to format a part of the card, always say no: that part is the system itself.

The card has three parts:

- `GAMESHELL`, the small part any PC can read: settings files (`wifi.txt`, `ssh-key.txt`, `testing.txt`), the kernel and
  `gs-log.txt`. `README.txt` there says what each file does.
- the system.
- `GAMES`, made the first time the GameShell starts, as large as the card allows: `games` (one folder for each system,
  as on 0.5), `saves`, `bios` and `music`.

## First start

Put the card in and switch the GameShell on. A logo shows until the menu is there; the first start takes longer, while
`GAMES` is made. Connect to Wi-Fi in Settings, Wi-Fi, or put a `wifi.txt` on `GAMESHELL` before:

```
ssid=My network
psk=my password
country=US
```

For a network that hides its name, add the line `hidden=yes`, or press SELECT in Settings, Wi-Fi and type the name.

The menu is 0.5's: Home, Retro Games, Indie Games, Warehouse, RetroArch, the other programs, Settings. Holding MENU
ends any game. Shift+Start and Shift+Select change the volume.

## Add games

- **Add games here.** Drop a file into the folder `games/Add games here` and the GameShell puts it where it belongs: a
  ROM into its system's folder, a zip of ROMs unpacked there, a PICO-8 or TIC-80 cart into its place, PICO-8's own
  `pico-8_*_raspi.zip` unpacked (the old one is kept). What it cannot place stays, with the reason in `Not sorted.txt`.
  A file is left alone until it has stopped growing.
- **Over the network.** Turn on TinyCloud (Home). It shows an address, for example `\\192.168.1.20`. Open
  it in Windows, log in with the name and key on the same page, and you see the folders `games`, `music`, `bios`,
  `saves` and `skins`. Drop files into `games`, `Add games here`.
- **With the card in a PC.** The `GAMES` part opens like a USB stick. Copy a 0.5 card's games folders as they are.
- **Warehouse.** Games from ClockworkPi's warehouse and any other you add by its GitHub address, as on 0.5. A few of
  them do not run here; the page says why. Its row `Themes` has themes for the menu, see [Themes](#themes).
- **Programs you bring yourself.** PICO-8 is sold by Lexaloffle and cannot be included: drop its zip as above. No.909,
  FloppyBird, NyanCat, Planet-Busters and GSPLauncher's games come from your 0.5 card's `games` folder. When something
  is missing, its menu entry says where to drop it.

Pictures for games: `<name of the game>.png` or `.jpg` beside it. Deleted games go to the `.Trash` folder of their
system until you empty it.

## Coming from D.E.O.T.

Its look is in Settings, Themes. D.E.O.T. V2 also added emulators and programs to 0.5. They are not on a GameShell OS
card, but you can bring them back.

1. Copy your old `games` folder onto `GAMES` as it is, with the saves in it. D.E.O.T. put some games into folders of its
   own (`GBA`, `GB`, `GBC`, `MegaDrive`): they show up in MGBA, GPSP, gpSP+ and PicoDrive+, at the top of the list.
2. Open Settings, Extras, with Wi-Fi on. A adds what you miss, after saying how large the download is; Y removes it
   again, and your games and saves stay. "Add everything from D.E.O.T." adds all of it. The new entry is in the menu at
   once.

| In Extras | Where it is then | Put games into |
| --- | --- | --- |
| ScummVM | Retro Games, SCUMMVM | `games/SCUMMVM`, one folder for each game |
| Heretic, Hexen, Strife | Retro Games, id | `games/id` |
| WonderSwan | Retro Games, Wswan | `games/WSWAN` |
| Virtual Boy (slow) | Retro Games, Virtual Boy | `games/VB` |
| PlayStation (RetroArch) | Retro Games, PCSX | `games/PCSX`, the same as Pcsx+ |
| Nintendo DS | Retro Games, Drastic+ | `games/NDS` |
| LowRes NX | Home, LowResNX | `games/LowResNX` |

**ScummVM.** Games in `games/SCUMMVM` are added to ScummVM's own list when it opens; a new game takes a moment the first
time. The D-pad moves the pointer, A is the left mouse button and B the right one. In the list, press A twice on a name
to start it, or choose it and click Start. In a game START opens ScummVM's menu (save, load, return to the list) and a
short press of MENU skips a scene. Holding MENU ends it all. In a few games A does not click, because ScummVM gives them
no key for it: Rise of the Dragon and the other Dynamix games, Eye of the Beholder and Grim Fandango.

**Heretic, Hexen, Strife.** The file has to be called `heretic`, `hexen` or `strife` with `.wad` at the end;
`hexdd.wad` needs `hexen.wad` beside it, and Strife takes its speech from `voices.wad`. The free versions of Heretic and
Hexen run too; the demo of Strife does not. MENU opens the game's menu, holding it ends the game. While Hexen is still
loading, a short press of MENU ends it, as Escape did on a PC.

| Button | Heretic | Hexen and Strife |
| --- | --- | --- |
| A | fire | fire |
| B | open, use | open, use |
| X (held) | step sideways | step sideways |
| Y | run | jump (you always run) |
| SELECT | map | map |
| START | use the chosen item | use the chosen item |
| Shift+X, Shift+Y | item to the left, to the right | item to the left, to the right |
| Shift+A, Shift+B | weapon before, next | Hexen: weapon before, next. Strife: next weapon, drop the item |

**Virtual Boy** games run at about four fifths of their speed.

**Nintendo DS.** DraStic is a program you buy, so it cannot be included or downloaded here. Copy your own `drastic`
folder, all of it, to `games/NDS/drastic`. Nobody has tried it on GameShell OS yet: please tell whether it works.

**LowRes NX** ends as soon as MENU is pressed, not only when it is held.

Not brought back: FinalBurn Neo, whose license does not fit this project for now (arcade games play in MAME, or bring
your own core to `apps/emulators`); Fceux+ and Ohboy+, whose games NESTOPIA and MGBA play; SamplerBox and BatMon; and
Mail, Manual and Operation, which came in Chinese only (your own copies in `apps/Menu` still show up).

## Diablo (DevilutionX)

DevilutionX plays Diablo, and Hellfire too, from your own copy: the game's files cannot be included. Add it in
Settings, Extras ("DevilutionX (Diablo)"; it is not one of D.E.O.T.'s, so "Add everything" leaves it out). It brings
DevilutionX to Home.

1. Find `DIABDAT.MPQ` in your Diablo folder: from GOG, from Battle.net (Blizzard's own release) or from the CD. For
   Hellfire also take `hellfire.mpq`, `hfmonk.mpq`, `hfmusic.mpq` and `hfvoice.mpq` (in its `HELLFIRE` folder in the
   Battle.net release).
2. Drop them into `games/Add games here`, or straight into `games/DevilutionX`.
3. Start DevilutionX from Home. The first start, and the first after you add a file, unpacks the files once and takes
   a few minutes. The screen says so until the game is there; holding MENU stops it, and the next start begins again.
   Saves go to `saves/DevilutionX`.

With Hellfire the game takes about 1.6 GB on the card: 0.7 GB of `.mpq` files and 0.9 GB unpacked.

| Button | In the game |
| --- | --- |
| D-pad | walk |
| B | attack, talk, take or put down in the inventory, OK in menus |
| A | choose a spell, back in menus |
| Y | pick up, open doors and chests, use an item |
| X | cast the spell |
| L, R | a health potion, a mana potion from the belt |
| START | the game's menu, skip a film |
| START with left, right, down | character, inventory, map |
| SELECT with the D-pad | move a pointer; SELECT with L or R clicks |

## RetroArch: picture effects and settings

Shift+MENU in a game opens RetroArch's menu, for the games that run in RetroArch.

**Picture effects.** Choose Shaders. If only "Video Shaders" is there, switch it on; the rest appears then. Load Preset,
`GameShell`, then one of these:

| Effect | For |
| --- | --- |
| Sharp | any game: clear edges instead of soft ones |
| Game Boy Advance colors, Game Boy Color colors | colors as those screens showed them |
| LCD grid | the look of a handheld's screen, best with Game Boy Advance games |

On a TV use only the two for colors. Sharp and LCD grid make games slow there: a TV has twelve times as many dots to draw.

An effect lasts until the game ends. "Save Preset" in the same place keeps it for this game, this emulator or all of them.
Effects of your own go to `~/.config/retroarch/shaders`, over SSH (see below).

**Filters** are RetroArch's older kind of effect: in its main menu, Settings, Video, Video Filter, `RetroArch`. The processor has to draw
them, and many are too slow. A filter stays on for all games until you choose "Remove Video Filter" in the same place.

**When RetroArch does not work any more:** Settings, "Restore RetroArch". It starts as on a new card next time. That covers its
settings and what you saved for single games or emulators: effects, buttons, options. Your games, saves, save states and
Button Layout stay.

The old settings are kept in `~/.config/retroarch/before`, in a folder with the date. To take them back, choose Restore RetroArch once
more, so that the new ones are out of the way. Then, over SSH and with your folder's name:

```
mv ~/.config/retroarch/before/"2026-12-24 13.10"/* ~/.config/retroarch/
```

## Speed

The processor runs at 1008 MHz. Settings, Speed can raise that to 1200 or 1400 MHz, for games that are a little too slow.
Choose a speed and answer Yes: the GameShell tests itself, for 1 minute at 1200 MHz and 3 minutes at 1400 MHz, and uses the
speed when it passes. "1008 MHz (normal)" switches it off again. No restart is needed.

**This is overclocking, and it is at your own risk, as on any other device.** Games can crash, a save can be lost, the
GameShell can freeze. The chip gets warmer and may wear out sooner, and a battery lasts less long. No two chips are the
same. We tried it on one GameShell, and that one has a heatsink. Yours may get warmer, may be slowed down by heat most of
the time, or may not take a speed at all. If you try it, with or without a heatsink, please
[tell us how it went](https://github.com/amd989/GameShell-OS/issues).

- **What 1200 MHz gives:** on our GameShell three emulators drew 17 to 18 % more pictures in the same time. With everything
  busy for half an hour it stayed at about 70 °C, and was slowed down to 1117 MHz on average.
- **Passing the test is not proof.** If games crash or behave oddly afterwards, go back to normal speed first.
- "Too warm to finish the test": the GameShell could not stay at that speed for half of the time. Let it cool down, or use
  a lower speed. Without a heatsink 1400 MHz may always end like this.
- **1400 MHz needs a battery.** On USB alone our GameShell switched itself off during that test. Nobody has told us yet that
  1400 MHz works with a battery, so please do if you try it.
- What the page calls 1400 MHz is 1392 MHz, the nearest step that the chip has.
- Every start is at normal speed. The chosen one comes on by itself about 40 seconds later, once everything runs.
  If you start a game before that, it can stay at normal speed until you are back in the menu.
- From 70 °C on the raised speeds are taken back step by step, and from 75 °C on also the normal one, as always.
- If the GameShell freezes, it starts again by itself after about 20 seconds, at normal speed, and asks whether you want
  to use the raised speed again. If it is off instead, press the power button. If you pull the power or the battery while it
  runs faster, it asks the same: it cannot tell the two apart. Switching off in the menu is fine.
- Updates from the menu and `gs-update` always run at normal speed. If you use `apt` yourself over SSH, choose normal
  speed before.

## Sleep

Press the power button for a moment: the screen goes dark, the green light stays on, and the GameShell sleeps. Press it
again and you are back where you were, in the middle of a game too. Sleep is also in Home and in Power Off (Y).

**Asleep is not off.** It still uses a little power, and whatever was not saved is lost when the battery runs empty or the
power goes. Save your game before a long break, and switch the GameShell off if you will not play for a day.

- **To switch it off,** choose Power Off in Home. If you want the power button to do that, as on 0.5, choose it in
  Settings, Power Button.
- **How long it lasts:** we measured 0.05 A at 5 V asleep and 0.17 to 0.20 A awake in the menu, on one GameShell and
  without a battery. Calculated from that, a full 1200 mAh battery is empty in less than a day of sleep, about 17 hours.
  Nobody has measured it with a battery yet, so please [tell us](https://github.com/amd989/GameShell-OS/issues) if you do.
- **Every half hour it looks at the battery,** with a dark screen. At 5 % and without a charger it ends the game and
  switches itself off, and says so at the next start. At 5 % it does not go to sleep either: the green light blinks fast
  for two seconds.
- **Everything stops while it sleeps:** music, downloads, TinyCloud, SSH, Bluetooth. Wi-Fi connects again after waking.
- **Not tried yet:** sleep while a TV is connected, or with a Bluetooth headset. If the picture or the sound does not come back,
  restart the GameShell, and please tell us.
- It does not sleep during an update or a speed test. A raised speed is off while it sleeps and comes back.
- **If it does not wake up properly,** it restarts by itself after about half a minute, and says so. After two times in a
  row the power button switches off again. To try once more, choose Sleep in Settings, Power Button.
- Settings, About says whether this GameShell can sleep. If it says "not available", or Settings, Power Button says
  "needs a restart", choose Sleep there and restart. The GameShell then tries the way of starting that sleep needs, and goes
  back to the old one by itself if that does not work.

## Themes

Settings, Themes has three looks: Default, as on 0.5, D.E.O.T. and D.E.O.T. Light. The last two bring D.E.O.T.'s colours,
icons and lettering, and in English its words for the menu: Retro Games is PLAY there, TinyCloud is CONNECT and Utils is
TOOLS. The boot picture stays ours. D.E.O.T.'s own light version could not be found, so the light one here is new. D.E.O.T.'s
look comes from ClockworkPi's [launcher_deot](https://github.com/clockworkpi/launcher_deot), by hi80482 and cuu, and
javelinface's D.E.O.T. V2 card.

Warehouse, Themes has themes other people made: A downloads one, A again puts it on, Y shows a picture and X removes it.
They come straight from their makers' pages on GitHub and are then in Settings, Themes too. The first time one is put on
can take some seconds. The list names who made each one: CanisMinor by canisminor1990, Greey by domichal, Kawaii by
jigglycrumb and OP1 by stingray, with links [in our warehouse](https://github.com/amd989/gameshell-warehouse). Thank you!

Other themes made for 0.5 work here as well. Copy each theme's whole folder into `skins`, over TinyCloud or with the card in a PC (on
`GAMES`), so that its `config.ini` is at `skins/<theme>/config.ini`. A 0.5 card has its own in `/home/cpi/skins`. Then
choose one in Settings, Themes. A theme may also have:

- `background.png`: a picture behind the pages, 320x240, as on 0.5. One larger than 1920x1080 is not shown.
- `words.ini`: its own words, in English only. One line for each, `Retro Games=PLAY`, below a first line `[Langs]`. The
  words it can change are in `/usr/share/gameshell/langs/00_English.ini`, and the names in the menu.

## BIOS files

Some systems need a file from the console's maker (`coleco.rom`, for example), which we may not include. The list of
games says which one. Put it into `bios` on `GAMES`, as you had it on 0.5.

## Updates

Settings, Update looks for new builds of GameShell OS and Debian's security updates and installs them together. They
come from packages.alejandro.md, signed. A build reaches you only after it was tried on a GameShell. A new kernel
keeps the one before it; if a GameShell does not start after an update, put `kernel=prev` into `gs.txt` on `GAMESHELL`.

## Testing builds

To try builds before they are promoted, put an empty file `testing.txt` on `GAMESHELL` and restart. Updates then come
from the testing builds. Remove the file to go back: what is installed stays until the next tried build is newer.
Please tell what you find on the ClockworkPi forum or in a GitHub issue.

## SSH

Off unless you turn it on. Either put your SSH public key into a file `ssh-key.txt` on `GAMESHELL` and restart, then
`ssh cpi@<address>`; or turn on TinyCloud, which shows a key made for this GameShell only. There are no passwords to
log in with. A PC at the USB port finds the GameShell at 192.168.10.1.

## Bluetooth

Headsets pair in Settings, Bluetooth. Sound to a headset has fewer cuts with the chip maker's patch
file, which we may not pass on: copy `/lib/firmware/brcm/bcm43438a1.hcd` from a 0.5 card onto `GAMESHELL` (older
GameShells: `bcm43438a0.hcd`) and keep it there.

## What differs from 0.5

- TinyCloud is off on a new card and has a key of its own on every GameShell, not `cpi` for everyone.
- A favourite stays in the list of games, with a heart. Right opens the favourites, as before.
- Plugged in, the GameShell does not switch itself off, whatever Power Options says. Its screen still goes dark.
- The battery can be shown as a number: Settings, Notifications, Battery percentage.
- SSH works with keys only.
- Saves live in `saves` beside `games`; they are found and moved there when a game starts. PocketSNES, PCSX and
  mupen64 kept theirs elsewhere on 0.5: copy those by hand (`README.txt` on `GAMESHELL` says from where). Saved states
  of 0.5 do not load.
- The power button puts it to sleep. Switching off is Power Off in Home, or choose it in Settings, Power Button.
- New: `Add games here`, updates from Settings, what D.E.O.T. had in Settings, Extras, its look in Settings, Themes, the wide menu and the sound on a TV, PICO-8 with A and B set.
- Left out: Bean, the GPU driver switch (one driver works) and LauncherGo (no license to pass it on).

## Licenses

GameShell OS is GPL-3.0. The emulators and programs on the card keep their own licenses, listed in
[licenses.md](os/licenses.md) and on the card in `/usr/share/doc/`. Several may only be passed on free of charge, so a
card or an image with GameShell OS on it must **never be sold**. Each release carries the source it was built from and
the list of Debian's packages in it, whose source Debian keeps at snapshot.debian.org.

Not affiliated with ClockworkPi.
