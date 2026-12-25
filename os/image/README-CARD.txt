GameShell OS: the part of the card a PC can always read.

Wi-Fi and SSH, if you want them. Make these two files here, then start the GameShell:
wifi.txt      ssid=My network
              psk=my password
              country=US
              hidden=yes       only for a network that hides its name
ssh-key.txt   your SSH *public* key. Then: ssh cpi@<address shown on the screen>
Without ssh-key.txt SSH stays off. There are no passwords to log in with.
Anyone holding this card can read wifi.txt.

Updates: Settings, Update. They come from packages.alejandro.md, only builds that were tried first. To try newer
ones before that, make an empty file testing.txt here and restart; remove it to go back (what is installed stays
until the next tried build is newer).

Fewer cuts in Bluetooth sound: copy /lib/firmware/brcm/bcm43438a1.hcd from ClockworkOS 0.5 to this place and keep it
here (older GameShells: bcm43438a0.hcd). It belongs to the chip's maker, so we cannot include it.

Games, music and saves are on the card's third part, "GAMES". The GameShell makes it the first time it starts.
On it: games, one folder for each system    saves, in the same folders
       bios, for files of the consoles      music
From a ClockworkOS 0.5 card: copy its games folders as they are. Saves that lie next to the games are found and copied
to "saves" when a game is started. Three emulators of 0.5 kept theirs elsewhere; copy these by hand:
  PocketSNES   /home/cpi/.snes96_snapshots/*.srm              to saves/PocketSNES
  PlayStation  /home/cpi/apps/emulators/.pcsx/memcards        to saves/PCSX
  Nintendo 64  files in /home/cpi/.local/share/mupen64plus/save   to saves/mupen64
Saved states of 0.5 do not work any more.
Some games need a file of their console, which we may not include; the list of games says which one (coleco.rom, for
example). Put it into "bios".

More for the drive GAMES:
  A picture for a game: <name of the game>.png or .jpg beside it.    Another name: a text file <game>.alias
  Deleted games: in the folder .Trash of their system, until you empty it.
  Skins of ClockworkOS 0.5: their folders into "skins". Then Settings, Theme Manager.
A computer at the USB port finds the GameShell at 192.168.10.1 (Windows 11, macOS, Linux).

This card may never be sold: several of the emulators on it may only be passed on free of charge. Who made them and
where their source is: /usr/share/doc/gs-emu-*/copyright

Windows may offer to FORMAT a part of this card. Always say no: that part is the system itself.

gs.txt        settings for starting up: kernel = new or prev (the one before), dclk = LCD clock divider
gs-log.txt    written about a minute after each start
kernel        the newest kernel and the one before it
sleep         what the GameShell needs for deep sleep
