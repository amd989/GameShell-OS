# Stage 4b part 3, Warehouse and Add games here: decisions made while building

Choices made while building, each with what it costs if it was wrong. What was seen on the device is in the
[findings](stage-4b-warehouse-findings.md).

## What the player notices

1. **Add games here is a folder in the games share, not part of the TinyCloud page** (owner, 2026-12-16: "the add
   folder should just be inside the games folder, it should not be part of the screen we already made"). Its
   `Read me.txt` says what it is for, and a missing program or emulator names it. *A player who never opens the share
   learns about it only when something is missing.*
2. **The same PICO-8 version dropped again is not unpacked again**: "PICO-8 X is already here" and the zip is removed.
   *Repairing a broken PICO-8 of the same version needs the old folder removed first.*
3. **Six Warehouse games are refused with a reason** (Ancient Abyss, ShiftQuest, Robots vs The World, Scratch, Omamori,
   Infected System). *A game that could run after all is refused until the list changes.*
4. **PICO-8 gets A and B when its keys are all zeros**; a player's own keys stay. *None.*
5. **The Warehouse icons are 0.5's** (GPL-3, as our skin), not new drawings. *None.*

## Inside

6. **The path unit watches with PathChanged only**, and the note file is written only when it changed: the read-me is
   always there, so DirectoryNotEmpty would start the sorter without end. *A file whose arrival systemd misses waits
   for the next change or the next start.*
7. **A Mac's leftovers (`._*`, `.DS_Store`) are dropped when a game is installed** and never kept as the player's files
   on an update; the archive's own folder is taken off while it is the only thing there; the page never starts a
   `.love` whose name begins with a dot. *A game that really ships a file named `._x` loses it.*
8. **gs-games brings python-is-python3 and python3-pygame**: Diner Mafia and Robosses start `python main.py` and run on
   Python 3. *A Python 2 game still fails, now with a Python error.*
9. **Store takes the known-games file as an argument** and has `where(item)`; a removed cart goes to `.Trash` beside it.
   *None.*
10. **Unpacking a download waits for the menu**: it happens only from the launcher's loop, never during a game. *A
    download that ends while a game runs is ready only after the game.*

## Later

11. **Our own warehouse, github.com/amd989/gameshell-warehouse, is built in, second after ClockworkPi's** (owner,
    2026-12-23). It cannot be removed, and one that was added by hand before is shown once. *A player who does not want
    it sees one row more.*
12. **Themes are a row of Warehouse with a list of its own, `themes.json` in our warehouse** (owner, 2026-12-28). A menu
    from before takes a theme in an ordinary list for a cart and puts it among the TIC-80 games, so it must not see one.
    *Themes of other warehouses are shown when their list has them, but would confuse older menus.*
13. **A theme is downloaded from its maker's repository, at one commit**: the known ones have no license, so we pass none
    on. The list says which of its pictures has which name here, and the GameShell copies them. Only what the menu reads is
    unpacked. *A theme whose maker takes it down cannot be downloaded any more; a newer version needs a new line in the
    list, and removing and downloading it again.*
14. **The list names who made each theme**, beside it on the GameShell and with links in our warehouse (owner, 2026-12-28:
    "are we able to give credit to these people?"). That is the designer, not who put it on GitHub. *None.*
15. **Pirate is not in the list**: it is only on its maker's Google Drive and has no license. *A player who wants it copies
    it into `skins` by hand; with its wide letters the outer keys of the keyboard are cut off.*
