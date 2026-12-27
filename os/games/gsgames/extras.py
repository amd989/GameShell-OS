"""What D.E.O.T. V2 had on top of ClockworkOS 0.5. Nobody gets these unasked: Settings > Extras adds each as a package
gs-extra-<id>, which brings a marker file, and the marker is what "added" means everywhere. This is the one table of them:
Retro Games, Home, the Extras page, the helper, Add games here and the packages (os/extras/build.sh) all read it."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from gsgames.apps import App
from gsgames.systems import Entry, _e

MARKS = Path("/usr/share/gameshell/extras")


@dataclass(frozen=True)
class Extra:
    id: str
    label: str                          # on the Extras page
    depends: tuple = ()                 # Debian's packages it needs
    entries: tuple[Entry, ...] = ()     # in Retro Games, under D.E.O.T.'s names
    app: App | None = None              # a program that its entry opens, in place of a list of games
    folders: tuple = ()                 # in games/, made once it is added
    drops: Mapping = field(default_factory=dict)        # {ending: folder} for Add games here
    note: str = ""                      # beside its value on the page
    built: bool = False                 # we build it (os/emulators/extras.tsv): that package is the extra
    deot: bool = True                   # D.E.O.T. V2 had it: "Add everything from D.E.O.T." adds it

    @property
    def package(self):
        return "gs-extra-" + self.id


EXTRAS = (
    # ScummVM keeps its own list of games: games/SCUMMVM has one folder for each
    Extra("scummvm", "ScummVM", ("scummvm",), (_e("SCUMMVM", "SCUMMVM", "", "app:scummvm"),),
          app=App("scummvm", "ScummVM", ("scummvm", "--savepath={data}/saves/SCUMMVM"), home="{home}"), folders=("SCUMMVM",)),
    # voices.wad belongs to Strife, which finds it beside its own file
    Extra("id", "Heretic, Hexen, Strife", ("chocolate-doom",), (_e("id", "id", "wad", "extra:id", hide=("voices.wad",)),),
          folders=("id",)),
    Extra("wswan", "WonderSwan", ("libretro-beetle-wswan",), (_e("Wswan", "WSWAN", "ws wsc zip 7z", "core:mednafen_wswan"),),
          folders=("WSWAN",), drops={"ws": "WSWAN", "wsc": "WSWAN"}),
    Extra("vb", "Virtual Boy (slow)", ("libretro-beetle-vb",), (_e("Virtual Boy", "VB", "vb vboy zip 7z", "core:mednafen_vb"),),
          folders=("VB",), drops={"vb": "VB", "vboy": "VB"}),
    # the folder of Pcsx+; the core does not know ccd
    Extra("pcsx-rearmed", "PlayStation (RetroArch)", (), (_e("PCSX", "PCSX", "bin cue img mdf pbp toc cbn m3u chd", "core:pcsx_rearmed"),),
          folders=("PCSX",), drops={"chd": "PCSX"}, built=True),
    # a closed program that we may not pass on: the player's own copy
    Extra("drastic", "Nintendo DS", (), (_e("Drastic+", "NDS", "nds zip 7z", "extra:drastic", hide=("drastic",)),), folders=("NDS",),
          drops={"nds": "NDS"}, note="not tested"),
    # its entry of Home comes in its package
    Extra("lowres-nx", "LowRes NX", (), folders=("LowResNX",), drops={"nx": "LowResNX"}, built=True),
    # Diablo from the player's own DIABDAT.MPQ (GOG, a CD); Hellfire's .mpq files go beside it. Its entry of Home comes
    # in its package and opens the row "devilutionx" of gsgames.apps.
    Extra("devilutionx", "DevilutionX (Diablo)", (), folders=("DevilutionX",), drops={"mpq": "DevilutionX"}, built=True,
          deot=False),
)
BY_ID = {x.id: x for x in EXTRAS}
RUNS = {e.run for x in EXTRAS for e in x.entries}      # emulators that come back from the Extras page


def added(marks=None):
    """The extras that are there, in the table's order."""
    marks = MARKS if marks is None else Path(marks)
    return tuple(x for x in EXTRAS if (marks / x.id).exists())


def entries(marks=None):
    """The entries of Retro Games that the added extras bring."""
    return tuple(e for x in added(marks) for e in x.entries)
