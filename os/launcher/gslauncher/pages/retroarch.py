"""RetroArch itself, without a game."""
from gsgames import play


def open(app):
    app.play(lambda: play.play(None, None, app.user, app.data))
