"""What happens while nobody presses anything, with the four profiles and the times of ClockworkOS 0.5."""

# seconds until the screen is dimmed, then until it is off, then until the countdown to switching off. 0: never
PROFILES = {"supersaving": (10, 30, 120), "powersaving": (40, 120, 300), "server": (40, 120, 0), "balance_saving": (40, 0, 0)}
DEFAULT = "balance_saving"


class Idle:
    def __init__(self, profile, now):
        self.profile = profile if isinstance(profile, str) and profile in PROFILES else DEFAULT
        self.state, self.since, self.busy = "on", now, False            # busy: something runs that must not be cut off
        self.plugged = False                        # on the charger or a computer: it rests, but stays on

    def back(self, now):
        self.state, self.since = "on", now

    def key(self, now):
        """"use" it, or "swallow" it: with a dark screen nobody can see what a button would do."""
        dark = self.state in ("off", "countdown")
        self.back(now)
        return "swallow" if dark else "use"

    def tick(self, now):
        """"dim", "off", "countdown" at the moment when it is time for it, else None."""
        steps = dict(zip(("on", "dim", "off"), zip(("dim", "off", "countdown"), PROFILES[self.profile])))
        if self.state not in steps:
            return None
        if self.busy and self.state != "on":
            self.since = now
            return None
        new, seconds = steps[self.state]
        if new == "countdown" and self.plugged:
            self.since = now
            return None
        if not seconds or now - self.since < seconds:
            return None
        self.state, self.since = new, now
        return new
