"""The title bar above a page and the footer below it. Numbers: docs/os/classic-launcher.md, sections 0 and 10."""
from dataclasses import dataclass

ICONS = "sys.py/gameshell/titlebar_icons/%s.png"
FOOTER = "sys.py/gameshell/footbar_icons/footbar.png"
CORNERS = "sys.py/gameshell/icons/roundcorners.png"
BUTTONS = ("nav", "x", "y", "a", "b", "select")     # the footer's pictures, from the top
SMALL = (18, 18)
BATTERY = (6, 15, 20, 30, 50, 60, 80, 90, 100)      # a step ends here
VOLUME = (10, 30, 70, 100)


@dataclass
class Status:
    """What the title bar shows. None: there is none, or nobody knows."""
    clock: str = ""
    battery: int | None = None
    charging: bool = False
    usb: bool = False                               # plugged in, also when the battery is full
    percent: bool = False                           # the battery as a number too (Settings, Notifications)
    volume: int | None = None                       # 0 to 100
    wifi: int | None = None                         # 0 to 100 when connected
    bluetooth: bool | None = None
    airplane: bool = False
    downloading: bool = False                       # Warehouse is downloading


def step(value, ends):
    return next((i for i, e in enumerate(ends) if value <= e), len(ends) - 1)


def wifi_frame(strength):
    """Frame of wifi.png: 0 for nothing, 1 to 4 for a quarter each."""
    return 0 if not strength else 1 + step(strength, (25, 50, 75, 100))


def title(c, text, status):
    c.surface.fill(c.theme.color("TitleBg"))
    c.icon(CORNERS, (0, 0), 0, (10, 10))
    c.icon(CORNERS, (c.width - 10, 0), 1, (10, 10))
    clock = c.text((c.width - 3, (24 - c.measure(status.clock, "varela", 12)[1]) / 2), status.clock, "varela", 12, "Text", align="right")
    left = clock.left
    if status.percent and status.battery is not None:
        number = "%d%%" % status.battery
        left = c.text((left - 5, (24 - c.measure(number, "varela", 11)[1]) / 2), number, "varela", 11, "Text", align="right").left - 1
    x, y = left - 54, 12
    c.icon(ICONS % "bluetooth", (x - 18, y), {True: 0, False: 1, None: 2}[status.bluetooth], SMALL, center=True)
    if status.downloading:
        c.icon(ICONS % "download", (x - 38, y), 0, SMALL, center=True)
    c.icon(ICONS % "soundvolume", (x, y), step(status.volume or 0, VOLUME), SMALL, center=True)
    c.icon(ICONS % "wifi", (x + 23, y), 5 if status.airplane else wifi_frame(status.wifi), SMALL, center=True)
    if status.battery is None:
        c.icon(ICONS % "battery_unknown", (x + 44, y), 0, SMALL, center=True)
    else:
        c.icon(ICONS % ("withcharging" if status.charging else "without_charging"), (x + 44, y), step(status.battery, BATTERY), SMALL, center=True)
    c.text((3, (24 - c.measure(text, "varela", 16)[1]) / 2), text, "varela", 16, "Text", width=x - (52 if status.downloading else 32))
    c.line((0, 24), (c.width, 24))


def footer(c, hints):
    """hints: what the buttons do here, by button. The order on the screen is the old launcher's: X, Y, A, B from the left.
    Where the words of a language need the room, "Nav" goes first, then the picture of the D-pad."""
    c.surface.fill(c.theme.color("White"))
    c.icon(CORNERS, (0, 10), 2, (10, 10))
    c.icon(CORNERS, (c.width - 10, 10), 3, (10, 10))

    def draw(button, x, text=None):
        text = c.lang.tr(hints[button]) if text is None else text
        c.icon(FOOTER, (x, 11), BUTTONS.index(button), SMALL, center=True)
        c.text((x + 12, 11 - c.measure(text, "veramono", 10)[1] / 2), text, "veramono", 10, "Text")
    used = 0
    for b in ("b", "a", "y", "x", "select"):
        if hints.get(b):
            used += 18 + c.measure(c.lang.tr(hints[b]), "veramono", 10)[0] + (5 if used else 0)
            draw(b, c.width - used)
    left = c.width - used - 9                       # where the first of them starts
    if hints.get("nav"):
        if 24 + c.measure(c.lang.tr(hints["nav"]), "veramono", 10)[0] <= left:
            draw("nav", 12)
        elif 21 <= left:
            draw("nav", 12, "")
    c.line((0, 0), (c.width, 0))
