# Stage 2: decisions made while building

Choices the plan did not settle, or that differ from it, each with what it costs if it was wrong.

## Games

1. The button layout switch also swaps A and B in the list itself, as 0.5's launcher did. (Owner asked for the switch)
2. A game that ends within three seconds counts as failed only if MENU was not pressed. *None seen.*
3. The list runs without a login session. With one, a game is told twice to end when switching off, and RetroArch then
   gives up without saving. *Screen or sound would be refused; both work.*
4. Amiga games start with the free AROS when there is no Kickstart file, instead of being refused. *A game that needs
   the real one shows AROS instead of a message.*
5. PlayStation memory cards are shared by all games, also those in subfolders. *None, a PlayStation does the same.*
6. mGBA, gpSP and Gambatte share their saves, as on 0.5. Tried with battery memory only. *A game with flash or EEPROM
   memory could lose its save when it is played in two emulators in turn.*
7. Saves of PocketSNES, pcsx and mupen64plus from a 0.5 card are copied by hand. The guide says where they are.

## System

8. The emulators are read into memory after the list is up. *35 seconds of reading at each start.*
9. Linux writes to the card after 5 seconds instead of 30. *Slightly more writing.*
10. Wi-Fi never gives up. *With a wrong password it keeps trying for ever.*
11. The sound driver waits 0.03 instead of 0.7 seconds for the amplifier. *The very first moment of sound may be softer.*

## Building

12. The emulators' tests run in their own container, with the ARM programs in a processor simulator. *None.*
13. Fuse is listed as "free of charge only", because the Spectrum's ROMs inside it may not be sold. *None, stricter than needed.*

## Not tried

- ColecoVision with a game: needs the owner's `coleco.rom`. Amiga with a game.
- Saves made inside Nintendo 64, PlayStation, Amiga, arcade, Lynx and Spectrum games, through switching off or a power cut.
- A power cut by pulling the plug. A hard reset of the processor stood in for it.
- Nintendo 64 and PlayStation with demanding games. The free ones are light.

## Small things left for later

- The kernel comment in `50gameshell` stands above the wrong line.
- Starting the same game again takes about a second longer than on 0.5. Most of it is loading the 3D driver.
