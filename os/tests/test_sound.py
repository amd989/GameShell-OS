"""The sound chip's switches. On a new card they are all off; then it does not only stay silent, it stops, and every
program that plays sound waits for it forever."""
import re
import pytest
from conftest import SRC
from gsbase import sound


class Mixer:
    def __init__(self, **values):
        self.now = {"AIF1 DA0 Playback Volume": "0,0", "DAC Playback Volume": "160,160", "Headphone Playback Volume": "43"}
        self.now.update({n: "off,off" for n, _ in sound.SWITCHES})
        self.now.update({k.replace("_", " "): v for k, v in values.items()})
        self.broken = ()

    def __call__(self, what, name, value=None):
        if name in self.broken:
            return None
        if what == "cset":
            self.now[name] = value
        return self.now.get(name)


def test_new_card_gets_sound():
    m = Mixer()
    assert sound.setup(m) == []
    assert all(m.now[n] == v for n, v in sound.SWITCHES + sound.VOLUMES)
    assert ("AIF1 Slot 0 Digital DAC Playback Switch", "on,on") in sound.SWITCHES


def test_the_owners_volume_is_kept():
    m = Mixer(AIF1_DA0_Playback_Volume="160,160", Headphone_Playback_Volume="12")
    sound.setup(m)
    assert m.now["Headphone Playback Volume"] == "12" and m.now["DAC Playback Switch"] == "on,on"


def test_turned_down_to_nothing_stays_so():
    m = Mixer(AIF1_DA0_Playback_Volume="160,160", Headphone_Playback_Volume="0")
    sound.setup(m)
    assert m.now["Headphone Playback Volume"] == "0"


def test_a_missing_control_is_named_and_does_not_stop_the_rest():
    m = Mixer()
    m.broken = ("DAC Playback Switch",)
    assert sound.setup(m) == ["DAC Playback Switch"]
    assert m.now["Headphone Playback Switch"] == "on,on"


@pytest.mark.parametrize("text, value", [
    ("numid=3,iface=MIXER,name='x'\n  ; type=INTEGER,access=rw---R--,values=2,min=0,max=192,step=0\n  : values=0,0\n  | dBscale\n", "0,0"),
    ("  ; type=BOOLEAN,access=rw------,values=2\n  : values=on,off\n", "on,off"), ("amixer: Cannot find the given element\n", None)])
def test_reading_amixer(text, value):
    assert sound.value(text) == value


def test_a_playing_sound_never_loses_every_output():
    """With the speaker switched off and no plug noticed, ALSA would stop the chip's clock, and every program that plays
    sound would wait for ever: a black screen in every game. One output inside is always there."""
    dts = (SRC / "kernel/dts/sun8i-r16-clockworkpi-cpi3.dts").read_text()
    card = dts[dts.index("&sound {"):]
    card = card[:card.index("};")]
    switched = set(re.findall(r'"([^"]+)"', re.search(r"pin-switches = (.*?);", card, re.S)[1])) | {"Headphone Jack"}     # the jack switches that one
    widgets = re.findall(r'"([^"]+)", "([^"]+)"', re.search(r"widgets =(.*?);", card, re.S)[1])
    routes = re.findall(r'"([^"]+)", "([^"]+)"', re.search(r"routing =(.*?);", card, re.S)[1])
    always = [name for kind, name in widgets if kind in ("Line", "Speaker", "Headphone") and name not in switched]
    assert any((name, "HP") in routes for name in always)
