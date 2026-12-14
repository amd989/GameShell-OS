"""Retro Games: one icon for each system."""
from gslauncher import card, menu
from gslauncher.page import Entry, IconPage
from gslauncher.pages import games


def open(app):
    app.push(IconPage("Retro Games", [Entry(e.name, icon, lambda e=e: games.open(app, e)) for e, icon in menu.systems(app.users_menu)]))
    found = card.note(app.card_note)
    if found and not app.card_said:                 # it is there, but something was wrong with it
        app.card_said = True
        app.say(found)
