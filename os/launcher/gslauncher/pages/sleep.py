"""Sleep on the home page, and what is said about it at the next start (gshelper/sleep.py knows what happened)."""
NEWS = {"new": "The power button now puts the GameShell to sleep. To switch it off, choose Power OFF in the menu. You can change this in Settings, Power Button.",
        "failed": "The GameShell did not wake up properly and restarted.",
        "twice": "The GameShell did not wake up properly and restarted. The power button switches it off again. To try Sleep again, choose it in Settings, Power Button.",
        "empty": "The battery was nearly empty, so the GameShell switched itself off while asleep."}


def news(app, what):
    def closed():
        app.sleep = ""                              # the helper may have been asked again meanwhile
        app.helper.ask("sleep-seen")
    app.say(NEWS[what], closed=closed)              # read, not only shown: the GameShell may be switched off before that


def open(app):
    app.do("sleep")
