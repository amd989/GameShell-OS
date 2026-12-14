"""The launcher of GameShell OS. It looks and behaves like the one of ClockworkOS 0.5 (docs/os/classic-launcher.md)."""
import os
import sys
import warnings

# Parts of pygame that are not used here; each would be read from the card at every start, numpy alone takes 1.5 s.
for _name in ("numpy", "pygame.font", "pygame.mixer", "pygame.mixer_music", "pygame.sndarray", "pygame.surfarray", "pygame.fastevent", "pygame.sprite",
              "pygame.cursors", "pygame.scrap"):
    sys.modules.setdefault(_name, None)
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
warnings.filterwarnings("ignore", "import |Your system is", RuntimeWarning)         # pygame missing them, and wishing for other chips
