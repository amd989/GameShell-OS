"""Task 2 of stage 4a: where sound goes, and the volume of that output. PipeWire is played by a recording of the real
one (os/tests/data/pw-dump-chip.json) with a Bluetooth headset added by hand."""
import asyncio
import copy
import json

import re

import pytest

from conftest import SRC
from test_helper_hardware import HP, SPEAKER, Mixer
from gshelper.sound import Sound
from gshelper.state import State
from gshelper.volume import Volume

CHIP = json.loads((SRC / "tests/data/pw-dump-chip.json").read_text())
BT_NAME = "bluez_output.41_42_33_58_11_B0.1"


def headset(id=90):
    n = copy.deepcopy(next(o for o in CHIP if o["id"] == 46))
    n["id"] = id
    n["info"]["props"].update({"device.api": "bluez5", "node.name": BT_NAME, "node.description": "KAKAO FRIENDS", "object.id": id, "api.bluez5.address": "41:42:33:58:11:B0"})
    return n


CHIP_NAME, HDMI_NAME = "alsa_output.platform-sound.playback.0.0", "alsa_output.platform-sound-hdmi.playback.0.0"


def hdmi(id=50, volumes=(1.0, 1.0)):
    """As on the owner's GameShell with a monitor (2026-12-22). It has no volumes until something has played there."""
    n = copy.deepcopy(next(o for o in CHIP if o["id"] == 46))
    n["id"] = id
    n["info"]["props"].update({"node.name": HDMI_NAME, "api.alsa.card.name": "HDMI", "object.id": id})
    n["info"].setdefault("params", {})["Props"] = [{"channelVolumes": list(volumes)}]
    return n


def default(name, chosen=None):
    """chosen: what the player picked, now or on an earlier day; WirePlumber keeps it."""
    m = copy.deepcopy(next(o for o in CHIP if (o.get("props") or {}).get("metadata.name") == "default"))
    m["metadata"][0]["value"] = {"name": name}
    if chosen:
        m["metadata"].append({"subject": 0, "key": "default.configured.audio.sink", "type": "Spa:String:JSON", "value": {"name": chosen}})
    return m


class Runs(list):
    async def __call__(self, *cmd):
        self.append(cmd)
        return 0, ""


@pytest.fixture
def snd(tmp_path):
    m = Mixer({HP: "50", SPEAKER: "on"})
    v = Volume(State(tmp_path / "s.json"), m, keypads=lambda: [], plugged=lambda: False)
    s = Sound(v, State(tmp_path / "s.json"), Runs())
    s.told = []
    s.tell = s.told.append
    v.sound = s
    s.feed(CHIP)
    return s


def do(x):
    return asyncio.run(x) if asyncio.iscoroutine(x) else x


def test_outputs_from_pipewire(snd):
    assert snd.outputs() == [{"id": 46, "name": "Speaker", "kind": "chip", "active": True, "level": snd.volume.level}]
    snd.feed([headset()])
    assert [(o["kind"], o["name"], o["active"]) for o in snd.outputs()] == [("chip", "Speaker", True), ("bluetooth", "KAKAO FRIENDS", False)]
    snd.feed([default(BT_NAME)])
    assert snd.active()["kind"] == "bluetooth"


def test_hdmi_is_an_output_of_its_own(snd):
    snd.feed([hdmi(), default(HDMI_NAME)])
    assert [(o["kind"], o["name"], o["active"]) for o in snd.outputs()] == [("chip", "Speaker", False), ("hdmi", "HDMI", True)]


def test_the_volume_keys_leave_the_speaker_alone_on_hdmi(snd):
    snd.feed([hdmi(), default(HDMI_NAME)])
    chip, level = dict(snd.volume.mixer), snd.active()["level"]
    snd.volume.key(-1)
    assert snd.active()["level"] == level - 1 and snd.volume.mixer == chip
    assert snd.run[-1] == ("wpctl", "set-volume", "50", "%.2f" % ((level - 1) / 9))


def test_hdmi_does_not_start_at_full_volume(snd):
    """PipeWire has a new output at 100 percent."""
    snd.feed([hdmi(), default(HDMI_NAME)])
    assert snd.active()["level"] == 6 and ("wpctl", "set-volume", "50", "%.2f" % (6 / 9)) in snd.run


def silence(run):
    return [c for c in run if "pw-play" in c]


def test_silence_first_so_that_hdmi_takes_a_volume(snd):
    """Until something has played there, PipeWire answers "ok" to a volume and forgets it: the first game would be at
    100 percent (owner's GameShell, 2026-12-22)."""
    snd.feed([hdmi(volumes=()), default(HDMI_NAME)])
    assert len(silence(snd.run)) == 1 and "/dev/zero" in silence(snd.run)[0] and HDMI_NAME in silence(snd.run)[0]
    snd.run.clear()
    snd.feed([hdmi()])                                             # now it has one: 100 percent
    assert snd.run == [("wpctl", "set-volume", "50", "%.2f" % (6 / 9))]
    snd.run.clear()
    snd.feed([hdmi(volumes=[(6 / 9) ** 3] * 2)])
    assert not snd.run


def test_a_headset_on_a_tv_needs_no_silence(snd):
    snd.feed([hdmi(volumes=()), headset(), default(BT_NAME)])
    assert not silence(snd.run)


def test_the_speaker_is_the_first_in_the_list(snd):
    snd.feed([hdmi(12), headset(11), default(HDMI_NAME)])          # PipeWire's numbers come in any order
    assert [o["kind"] for o in snd.outputs()] == ["chip", "hdmi", "bluetooth"]


def test_hdmi_keeps_its_level_over_a_restart(snd, tmp_path):
    snd.feed([hdmi(), default(HDMI_NAME)])
    snd.volume.key(-1)
    s = Sound(snd.volume, State(tmp_path / "s.json"), Runs())
    s.feed(CHIP + [hdmi(), default(HDMI_NAME)])
    assert s.active()["level"] == 5 and ("wpctl", "set-volume", "50", "%.2f" % (5 / 9)) in s.run


def choose(name):
    """Not wpctl set-default: on 32-bit ARM, WirePlumber 0.5.8's answers "Node not found" for every output."""
    return ("pw-metadata", "0", "default.configured.audio.sink", json.dumps({"name": name}), "Spa:String:JSON")


TO_HDMI = choose(HDMI_NAME)


def test_a_start_on_a_tv_plays_there_even_when_the_speaker_was_chosen_once(snd):
    snd.feed([hdmi(), default(CHIP_NAME, chosen=CHIP_NAME)])
    assert snd.run.count(TO_HDMI) == 1
    snd.feed([hdmi(), default(CHIP_NAME, chosen=CHIP_NAME)])       # the speaker again, chosen on the TV: it stays
    assert snd.run.count(TO_HDMI) == 1


def test_the_parts_of_the_sound_system_come_in_any_order(snd):
    """The first start on gs16 stayed on the speaker: HDMI was there before the saved choice (2026-12-23)."""
    chip = [o for o in CHIP if o["id"] == 46]
    parts = {"hdmi": [hdmi()], "chip": chip, "ready": [default(HDMI_NAME)], "saved": [default(CHIP_NAME, chosen=CHIP_NAME)]}
    for order in (("hdmi", "ready", "saved", "chip"), ("ready", "hdmi", "chip", "saved"), ("hdmi", "ready", "chip", "saved"),
                  ("chip", "saved", "hdmi"), ("saved", "hdmi", "chip"), ("chip", "hdmi", "saved")):
        s = Sound(snd.volume, snd.state, Runs())
        for part in order:
            s.feed(parts[part])
        assert s.run.count(TO_HDMI) == 1, order


def test_the_speaker_chosen_on_a_tv_stays(snd):
    snd.feed([hdmi(), default(HDMI_NAME)])                         # by its rank, nothing to do
    do(snd.output(46))
    snd.feed([default(CHIP_NAME, chosen=CHIP_NAME)])
    assert TO_HDMI not in snd.run


def test_a_chosen_headset_stays_on_a_tv(snd):
    snd.feed([hdmi(), headset(), default(BT_NAME, chosen=BT_NAME)])
    assert TO_HDMI not in snd.run


def test_a_headset_that_goes_away(snd):
    snd.feed([headset(), default(BT_NAME)])
    snd.feed([{"id": 90, "info": None}, default("alsa_output.platform-sound.playback.0.0")])
    assert [o["kind"] for o in snd.outputs()] == ["chip"] and snd.active()["kind"] == "chip"


def test_volume_keys_follow_the_output(snd):
    snd.feed([headset(), default(BT_NAME)])
    chip = dict(snd.volume.mixer)
    level = snd.active()["level"]
    snd.volume.key(1)
    assert snd.active()["level"] == level + 1 and snd.volume.mixer == chip
    assert snd.run[-1] == ("wpctl", "set-volume", "90", "%.2f" % ((level + 1) / 9))
    snd.feed([default("alsa_output.platform-sound.playback.0.0")])
    snd.volume.key(-1)
    assert snd.volume.mixer[HP] != chip[HP]


def test_each_output_keeps_its_level(snd):
    snd.feed([headset(), default(BT_NAME)])
    for _ in range(3):
        snd.volume.key(-1)
    kept = snd.active()["level"]
    snd.feed([{"id": 90, "info": None}, default("alsa_output.platform-sound.playback.0.0")])
    snd.feed([headset(91), default(BT_NAME)])                     # it came back, under another number
    assert snd.active()["level"] == kept and snd.run[-1] == ("wpctl", "set-volume", "91", "%.2f" % (kept / 9))


def test_the_title_bar_shows_the_level_of_the_output_in_use(snd):
    snd.feed([headset(), default(BT_NAME)])
    snd.volume.key(1)
    assert snd.volume.percent == snd.active()["level"] * 100 // 9 or snd.volume.percent > 0
    assert snd.told[-1] == {"event": "output", "id": 90, "kind": "bluetooth", "name": "KAKAO FRIENDS", "level": snd.active()["level"]}


def test_choosing_an_output_moves_what_plays(snd):
    snd.feed([headset()])
    do(snd.output(90))
    assert snd.run[-1] == choose(BT_NAME)
    with pytest.raises(Exception):
        do(snd.output(12345))


def test_pipewire_not_there_is_the_chip(tmp_path):
    v = Volume(State(tmp_path / "s.json"), Mixer({HP: "50", SPEAKER: "on"}), keypads=lambda: [])
    s = Sound(v, State(tmp_path / "s.json"), Runs())
    v.sound = s
    assert [o["kind"] for o in s.outputs()] == ["chip"]
    v.key(1)
    assert v.level == 1 + Volume(State(tmp_path / "t.json"), Mixer({HP: "50"}), keypads=lambda: []).level and not s.run


def test_changes_are_told(snd):
    snd.feed([headset()])
    snd.feed([default(BT_NAME)])
    assert snd.told[-1]["kind"] == "bluetooth"
    n = len(snd.told)
    snd.feed([default(BT_NAME)])                                   # nothing new
    assert len(snd.told) == n


def test_monitor_output_comes_in_pieces(snd):
    """pw-dump --monitor writes one JSON list after the other, split anywhere."""
    text = json.dumps([headset()]) + "\n" + json.dumps([default(BT_NAME)])
    for part in (text[:37], text[37:250], text[250:]):
        snd.read(part)
    assert snd.active()["kind"] == "bluetooth"


def test_a_headset_that_changed_its_own_volume(snd):
    """Its buttons change the volume in PipeWire; the next key press goes on from there, not from what we stored."""
    h = headset()
    h["info"]["params"]["Props"][0]["channelVolumes"] = [0.2 ** 3, 0.2 ** 3]        # wpctl's 0.20 is 0.008 inside
    snd.feed([h, default(BT_NAME)])
    assert snd.active()["level"] == 2
    snd.volume.key(1)
    assert snd.run[-1] == ("wpctl", "set-volume", "90", "%.2f" % (3 / 9))


class Radio(Runs):
    """hcitool con as on the owner's GameShell, with the headset as connection 11."""
    connected = True

    async def __call__(self, *cmd):
        self.append(cmd)
        if cmd == ("hcitool", "con") and self.connected:
            return 0, "Connections:\n\t> ACL 41:42:33:58:11:B0 handle 11 state 1 lm CENTRAL AUTH ENCRYPT \n"
        return 0, "Connections:\n" if cmd == ("hcitool", "con") else ""


HIGH = ("hcitool", "cmd", "0x3f", "0x057", "0x0b", "0x00", "0xff")


@pytest.fixture
def radio(snd):
    snd.run = Radio()
    return snd


def test_a_headset_gets_the_radio_before_wi_fi(radio):
    """The chip shares its radio between Wi-Fi and Bluetooth. Android tells Broadcom chips which link carries music
    (vendor command Set ACL Priority); Linux never does, and music on a headset broke up (owner, 2026-12-15). Measured:
    gaps of 120 ms without it, none over 15 ms with it."""
    radio.feed([headset()])
    assert HIGH in radio.run


def test_once_for_each_connection(radio):
    radio.feed([headset()])
    radio.feed([headset()])                                    # a change of the same output, such as its volume
    assert radio.run.count(HIGH) == 1
    radio.feed([{"id": 90, "info": None}])                     # switched off
    radio.feed([headset()])                                    # on again: a new connection, maybe another number
    assert radio.run.count(HIGH) == 2


def test_nothing_is_sent_without_a_connection(radio):
    radio.run.connected = False
    radio.feed([headset()])
    assert not [c for c in radio.run if c[:2] == ("hcitool", "cmd")]


def test_hcitool_is_there_on_every_card():
    control = (SRC / "launcher/build.sh").read_text()
    assert re.search(r"Depends:.*\bbluez\b", control)          # hcitool comes with it


def test_a_headset_switched_off_is_noticed_within_seconds(radio):
    """A headset that is just switched off says nothing: the link ends when the chip has heard nothing for the
    supervision timeout, 20 s unless told otherwise, and the speaker took over after almost 30 s (owner, 2026-12-15).
    5 s, as Android sets it: 8000 slots of 0.625 ms."""
    radio.feed([headset()])
    # hcitool lst sends Write Link Supervision Timeout (OGF 0x03, OCF 0x0037); the chip refused a hand-made 0x02/0x000e
    assert ("hcitool", "lst", "41:42:33:58:11:B0", "8000") in radio.run
