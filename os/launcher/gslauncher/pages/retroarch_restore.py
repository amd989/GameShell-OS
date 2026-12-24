"""Restore RetroArch: for when a wrong setting has made it unusable. What it covers is in gsgames/settings.py."""
from gsgames import settings


def _restore(app):
    try:
        settings.restore(app.user)
    except OSError:
        return app.say("That did not work.")
    app.say("Done. RetroArch starts with our settings next time.")


def open(app):
    app.ask("Put RetroArch's settings back to how they came? Your games and saves stay.", "Yes", lambda: _restore(app), title="Restore RetroArch")
