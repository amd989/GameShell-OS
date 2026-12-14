"""Reload UI: the launcher starts anew, with entries and skins that were copied meanwhile."""
import os
import sys


def open(app):
    app.canvas.close()
    os.execv(sys.executable, [sys.executable, *sys.argv])
