"""Task 1 of stage 4a: one sound server (PipeWire) for every program, and the way around it when it is not there."""
import re
import socket
import threading

import pytest

from conftest import SRC
from gsgames import play, settings

ASOUND = SRC / "games/files/etc/asound.conf"
PW = SRC / "launcher/files/usr/share/pipewire/pipewire.conf.d/50-gameshell.conf"
WP = SRC / "launcher/files/usr/share/wireplumber/wireplumber.conf.d/50-gameshell.conf"
UNITS = SRC / "launcher/files/usr/lib/systemd/user"


def _block(text, name):
    """The part of ALSA's configuration that defines this name."""
    return re.search(r"%s\s*\{(.*?)\n\}" % re.escape(name), text, re.S)[1]


def test_default_goes_to_pipewire():
    text = ASOUND.read_text()
    assert re.search(r"type\s+pipewire", _block(text, "pcm.!default")) and "hw:0,0" not in _block(text, "pcm.!default")


def test_the_chip_is_one_plain_output():
    """Without ALSA's card profiles: speaker, headphones and "Wired headphones only" stay with the kernel and our helper."""
    wp = WP.read_text()
    assert re.search(r"api\.alsa\.use-acp\s*=\s*false", wp) and "alsa_card" in wp
    pw = PW.read_text()
    rates = re.search(r"default\.clock\.allowed-rates\s*=\s*\[([^\]]*)\]", pw)[1].split()
    assert set(rates) >= {"44100", "48000"}


def test_hdmi_comes_before_the_speaker_and_after_a_headset():
    """ALSA's outputs rank 1000, a Bluetooth headset 1010. The HDMI port has no microphone."""
    wp = WP.read_text()
    out = re.search(r"~alsa_output\.platform-sound-hdmi\.\*.*?priority\.session\s*=\s*(\d+)", wp, re.S)
    assert 1000 < int(out[1]) < 1010
    assert re.search(r"~alsa_input\.platform-sound-hdmi\.\*.*?node\.disabled\s*=\s*true", wp, re.S)


def test_hdmi_sound_is_in_the_device_tree():
    """The node's name in PipeWire comes from here: platform-sound-hdmi."""
    dts = (SRC / "kernel/dts/sun8i-r16-clockworkpi-cpi3-hdmi.dts").read_text()
    assert re.search(r"^\tsound-hdmi \{", dts, re.M) and 'pins = "PB4", "PB5", "PB6"' in dts and 'function = "i2s0"' in dts


def test_bluetooth_without_a_desktop():
    assert re.search(r"monitor\.bluez\.seat-monitoring\s*=\s*disabled", WP.read_text())


def test_pipewire_starts_again_when_it_stops():
    for unit in ("pipewire", "wireplumber"):
        text = (UNITS / ("%s.service.d/gameshell.conf" % unit)).read_text()
        assert "Restart=always" in text and re.search(r"RestartSec=1\b", text)


def test_cpi_has_a_sound_server_from_the_start():
    """Games run without a login; the user manager of cpi has to run anyway."""
    post = (SRC / "launcher/postinst").read_text()
    assert "/var/lib/systemd/linger/cpi" in post and "--global enable pipewire.socket pipewire.service wireplumber.service" in post
    control = (SRC / "launcher/build.sh").read_text()
    for p in ("pipewire", "wireplumber", "pipewire-alsa", "libspa-0.2-bluetooth"):
        assert re.search(r"\b%s\b" % re.escape(p), control)
    assert "pipewire-pulse" not in control


@pytest.fixture
def runtime(tmp_path):
    return tmp_path


def listening(path):
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(path))
    s.listen()
    threading.Thread(target=lambda: s.accept(), daemon=True).start()
    return s


def test_games_go_straight_to_the_chip_without_pipewire(runtime):
    env = play.sound_env(runtime)
    assert env == {"AUDIODEV": "plughw:0,0", "SDL_AUDIODRIVER": "alsa"}
    assert 'audio_device = "plughw:0,0"' in settings.run_config("/s", "/s", "/b", "xbox", audio="plughw:0,0")


def test_games_find_pipewire_without_a_login(runtime, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/gameshell")                # the launcher's own
    s = listening(runtime / "pipewire-0")
    try:
        env = play.sound_env(runtime, works=lambda runtime: True)
    finally:
        s.close()
    assert env == {"PIPEWIRE_RUNTIME_DIR": str(runtime), "AUDIODEV": "default", "SDL_AUDIODRIVER": "alsa"}


def test_a_socket_that_does_not_answer_counts_as_none(runtime):
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(runtime / "pipewire-0"))                                     # left behind by one that crashed
    s.close()
    assert play.sound_env(runtime)["AUDIODEV"] == "plughw:0,0"
    (runtime / "pipewire-0").unlink()
    (runtime / "pipewire-0").mkdir()
    assert play.sound_env(runtime)["AUDIODEV"] == "plughw:0,0"


def test_every_game_gets_it(monkeypatch, tmp_path):
    monkeypatch.setattr(play, "sound_env", lambda runtime=None: {"AUDIODEV": "plughw:0,0", "SDL_AUDIODRIVER": "alsa"})
    env = play._environment()
    assert env["AUDIODEV"] == "plughw:0,0"


def test_the_menu_comes_before_the_sound_server():
    """Both want the processor at the start, and nothing plays sound before the menu is there."""
    unit = (SRC / "launcher/files/usr/lib/systemd/system/user@1000.service.d/gameshell.conf").read_text()
    assert re.search(r"^After=.*gs-launcher\.service", unit, re.M)



@pytest.mark.parametrize("unit", ["user@1000.service.d/gameshell.conf",     # PipeWire, WirePlumber, MPD
                                  "gs-launcher.service"])                   # the games' own sound threads
def test_sound_threads_may_take_real_time_priority(unit):
    """Without RTKit (a recommendation, which our apt settings leave out) and without the pipewire group, PipeWire's
    sound thread waits behind a busy game: music on a Bluetooth headset broke up under a SNES game (owner, 2026-12-15)."""
    text = (SRC / "launcher/files/usr/lib/systemd/system" / unit).read_text()
    assert re.search(r"^LimitRTPRIO=95$", text, re.M) and re.search(r"^LimitNICE=-19$", text, re.M)


def test_only_the_user_services_we_need():
    post = (SRC / "launcher/postinst").read_text()
    off, on = post.index("--global disable filter-chain.service mpris-proxy.service"), post.index("--global enable pipewire.socket")
    assert off < on                         # filter-chain's [Install] takes pipewire.socket with it when it is switched off


def test_a_socket_that_takes_calls_but_never_answers_counts_as_none(runtime):
    """systemd holds PipeWire's socket while PipeWire itself hangs or has not started: games must not go there."""
    s = listening(runtime / "pipewire-0")
    try:
        assert play.sound_env(runtime, works=lambda runtime: False)["AUDIODEV"] == "plughw:0,0"
        assert play.sound_env(runtime)["AUDIODEV"] == "plughw:0,0"              # no wpctl here: it cannot answer
    finally:
        s.close()
