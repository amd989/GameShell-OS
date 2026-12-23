"""Retro Games: one icon for each system."""
from gsgames import extras, play
from gslauncher import card, menu
from gslauncher.page import Entry, IconPage
from gslauncher.pages import games


def _enter(app, e):
    kind, _, name = e.run.partition(":")
    if kind != "app":
        return games.open(app, e)
    wrong = app.card()                              # ScummVM: a list of games of its own
    if wrong:
        app.say(wrong)
    else:
        app.play(lambda: play.run_extra(extras.BY_ID[name], app.data, app.user))


def open(app):
    app.push(IconPage("Retro Games", [Entry(e.name, icon, lambda e=e: _enter(app, e)) for e, icon in menu.systems(app.users_menu)]))
    found = card.note(app.card_note)
    if found and not app.card_said:                 # it is there, but something was wrong with it
        app.card_said = True
        app.say(found)
