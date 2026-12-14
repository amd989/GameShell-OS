"""Is the games part of the card there? gs-card checks it at every start, which takes longest after a power cut."""
import os
from pathlib import Path

NOTE = Path("/run/gs-card.txt")
CHECKING = "The card is being checked. One moment."


def note(path=NOTE):
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def trouble(data, path=NOTE, mounted=os.path.ismount):
    return "" if mounted(data) else note(path) or CHECKING
