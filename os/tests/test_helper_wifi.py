"""Networks, against a pretend NetworkManager on a real bus. The real one is tried on the device."""
import asyncio
import json
import logging

import pytest
from dbus_fast import Variant

from pretend_bus import on_a_bus, settled
from pretend_nm import N, ROOT, Nm
from gshelper.bus import Failed, Mirror
from gshelper.server import Helper, Refused
from gshelper.wifi import Wifi


def network(**options):
    return on_a_bus(lambda: Nm(**options), lambda bus: Wifi(Mirror(bus, N, "/org/freedesktop"), patience=2.0))


def hexed(name):
    return name.encode().hex()


async def names(w):
    return [n["name"] for n in (await w.list())["networks"]]


# ---- the mirror
@network()
async def test_mirror_follows_changes(nm, w):
    nm.network(b"Cafe", 40)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    nm.device.to(50)
    await settled(lambda: next(p for _, p in w.mirror.of("Device"))["State"] == 50)
    nm.gone(next(iter(nm.aps)))
    await settled(lambda: not list(w.mirror.of("AccessPoint")))


@network()
async def test_service_that_ends_and_comes_back(nm, w):
    nm.network(b"Cafe", 40)
    nm.stop()
    await settled(lambda: not w.mirror.objects)
    with pytest.raises(Refused):
        await w.list()
    new = Nm()
    await new.start()
    new.network(b"Other", 40)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    assert await names(w) == ["Other"]


@network()
async def test_errors_have_a_name(nm, w):
    nm.busy = True
    with pytest.raises(Failed) as e:
        await w.mirror.call(ROOT + "/Devices/2", "Device.Wireless.RequestScan", "a{sv}", {})
    assert e.value.name.endswith("NotAllowed")


# ---- the list
@network()
async def test_list_joins_access_points_of_one_network_and_sorts_by_strength(nm, w):
    nm.network(b"Home", 30), nm.network(b"Cafe", 60, "open"), nm.network(b"Home", 80), nm.network(b"Work", 90, "company")
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 4)
    n = (await w.list())["networks"]
    assert [(x["name"], x["strength"], x["kind"]) for x in n] == [("Work", 90, "other"), ("Home", 80, "password"), ("Cafe", 60, "open")]
    assert not any(x["known"] or x["connected"] for x in n)


@network()
async def test_connected_network_comes_first(nm, w):
    nm.network(b"Cafe", 90), nm.network(b"Home", 30)
    nm.known(b"Home")
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 2)
    assert await w.connect(hexed("Home")) == "ok"
    first = (await w.list())["networks"][0]
    assert first["name"] == "Home" and first["known"] and first["connected"] and w.strength() == 30


@network()
async def test_names_that_are_not_text(nm, w):
    for ssid in (b"", b"\0\0\0", b"\xff\xfe", "Café ☕".encode(), b"a\nb", b"x" * 32):
        nm.network(ssid, 50)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 6)
    n = (await w.list())["networks"]
    assert {x["name"] for x in n} == {"��", "Café ☕", "a�b", "x" * 32}             # without a name: left out
    assert await w.connect(b"\xff\xfe".hex(), "12345678") == "ok"
    json.dumps(n)


@network()
async def test_scan_waits_for_the_result(nm, w):
    nm.later = [(b"New", 50)]
    assert [n["name"] for n in (await w.scan())["networks"]] == ["New"]


@network()
async def test_scan_too_soon_after_the_last(nm, w):
    nm.network(b"Old"), setattr(nm, "busy", True)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    assert [n["name"] for n in (await w.scan())["networks"]] == ["Old"]


@network(chip=False)
async def test_no_chip(nm, w):
    with pytest.raises(Refused, match="No Wi-Fi was found"):
        await w.list()
    assert w.strength() is None


@network()
async def test_airplane_mode(nm, w):
    nm.manager.on = False
    nm.manager.emit_properties_changed({"WirelessEnabled": False})
    await settled(lambda: not w.mirror.get(ROOT, "")["WirelessEnabled"])
    for f in (w.list, w.scan, lambda: w.connect(hexed("x"))):
        with pytest.raises(Refused, match="Airplane Mode is on"):
            await f()


# ---- connecting
@pytest.mark.parametrize("kind", ["open", "wpa2", "wpa3", "wpa2+wpa3"])
@network()
async def test_connect(nm, w, kind):
    nm.network(b"Cafe", 60, kind)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    assert await w.connect(hexed("Cafe"), *([] if kind == "open" else ["12345678"])) == "ok"
    kept = list(nm.connections.values())
    assert len(kept) == 1 and not kept[0].memory and nm.asked == ["new"]
    assert kept[0].settings["connection"]["autoconnect-retries"].value == 0                       # never gives up later
    assert (await w.info(hexed("Cafe")))["address"] == "192.168.1.117"


@pytest.mark.parametrize("reason, why", [(7, "password"), (8, "password"), (9, "password"), (53, "gone"), (10, "other")])
@network()
async def test_why_it_failed(nm, w, reason, why):
    nm.no = reason
    nm.network(b"Cafe", 60)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    assert await w.connect(hexed("Cafe"), "wrong password") == why
    assert not nm.connections


@network()
async def test_no_address(nm, w):
    nm.silent = True
    nm.network(b"Cafe", 60)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    assert await w.connect(hexed("Cafe"), "12345678") == "address"


@network()
async def test_a_failed_new_network_is_not_kept_and_the_old_one_comes_back(nm, w):
    home = nm.known(b"Home")
    nm.network(b"Home", 60), nm.network(b"Cafe", 60)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 2)
    await w.connect(hexed("Home"))
    assert await w.connect(hexed("Cafe"), "wrong password") == "password"
    assert list(nm.connections) == [home]
    await settled(lambda: nm.device.state == 100)
    assert (await w.list())["networks"][0]["name"] == "Home"


@network()
async def test_a_new_password_replaces_the_old_one_only_when_it_works(nm, w):
    old = nm.known(b"Home", "old password")
    nm.network(b"Home", 60, "wpa2", "new password")
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    assert await w.connect(hexed("Home")) == "password" and list(nm.connections) == [old]
    assert await w.connect(hexed("Home"), "typing error") == "password" and list(nm.connections) == [old]
    assert await w.connect(hexed("Home"), "new password") == "ok"
    assert len(nm.connections) == 1 and old not in nm.connections


@network()
async def test_cancel(nm, w):
    home = nm.known(b"Home")
    nm.network(b"Home", 60), nm.network(b"Cafe", 60)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 2)
    await w.connect(hexed("Home"))
    nm.stuck = True
    going = asyncio.create_task(w.connect(hexed("Cafe"), "12345678"))
    await settled(lambda: nm.device.state == 50 and "new" in nm.asked)
    nm.stuck = False
    await w.cancel()
    assert await going == "cancelled" and list(nm.connections) == [home]
    await settled(lambda: nm.device.state == 100)
    await w.cancel()                                # nothing to cancel


@network()
async def test_nothing_happens_at_all(nm, w):
    nm.network(b"Cafe", 60)
    nm.stuck, w.patience = True, 0.2
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    assert await w.connect(hexed("Cafe"), "12345678") == "other" and not nm.connections


@network()
async def test_what_cannot_work_is_not_tried(nm, w):
    nm.network(b"Work", 60, "company"), nm.network(b"Cafe", 60), nm.network(b"Old", 60, "wep")
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 3)
    for name, password, say in (("Work", "12345678", "kind of network"), ("Old", "12345678", "kind of network"), ("Cafe", "short", "at least 8"), ("Cafe", "x" * 64, "at least 8"), ("Cafe", None, "password")):
        with pytest.raises(Refused, match=say):
            await w.connect(hexed(name), *([password] if password else []))
    for bad in ("zz", "", "0" * 66):
        with pytest.raises(Refused):
            await w.connect(bad)
    assert await w.connect(hexed("Left"), "12345678") == "gone"
    assert await w.connect(hexed("Cafe"), "a" * 64) == "password"                                # 64 digits: the key itself
    assert nm.asked == ["new"] + [a for a in nm.asked if a.startswith("delete")]


@network()
async def test_the_password_is_not_in_the_log_or_in_an_event(nm, w):
    heard = []
    h = logging.Handler()
    h.emit = lambda r: heard.append(r.getMessage())
    logging.getLogger().addHandler(h), logging.getLogger().setLevel(logging.DEBUG)
    try:
        helper = Helper([w])
        w.tell = lambda e: heard.append(str(e))
        nm.network(b"Cafe", 60)
        await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
        ask = lambda **q: helper.answer(json.dumps({"id": 1, **q}).encode())
        await ask(do="wifi-list")
        assert (await ask(do="wifi-connect", network=hexed("Cafe"), password="secret wrong"))["value"] == "password"
        nm.stop()
        await settled(lambda: not w.mirror.objects)
        await ask(do="wifi-connect", network=hexed("Cafe"), password="secret again")
        w.connect = None
        helper.commands["wifi-connect"] = (lambda network, password: 1 / 0, helper.commands["wifi-connect"][1])
        assert not (await ask(do="wifi-connect", password="secret third", network=hexed("Cafe")))["ok"]
    finally:
        logging.getLogger().removeHandler(h), logging.getLogger().setLevel(logging.WARNING)
    assert heard and not [x for x in heard if "secret" in x]


# ---- known ones
@network()
async def test_forget_and_disconnect(nm, w):
    card = nm.known(b"Home", id="card")
    nm.network(b"Home", 60), nm.network(b"Cafe", 60)
    nm.known(b"Cafe")
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 2)
    assert {n["name"]: n["known"] for n in (await w.list())["networks"]} == {"Home": True, "Cafe": True}
    await w.connect(hexed("Cafe"))
    await w.disconnect()
    assert w.strength() is None and len(nm.connections) == 2
    assert await w.forget(hexed("Cafe")) is False and list(nm.connections) == [card]
    assert await w.forget(hexed("Home")) is True                # it is in wifi.txt, so it comes back with the next start
    assert not nm.connections


@network()
async def test_info(nm, w):
    nm.network(b"Cafe", 61, "wpa2+wpa3"), nm.network(b"Open", 10, "open")
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 2)
    i = await w.info(hexed("Cafe"))
    assert i == {"name": "Cafe", "strength": 61, "kind": "password", "known": False, "connected": False, "address": None, "mac": "B8:27:EB:00:00:01",
                 "router": "00:11:22:33:44:01", "network": hexed("Cafe")}
    await w.connect(hexed("Cafe"), "12345678")
    assert (await w.info(hexed("Cafe")))["address"] == "192.168.1.117" and (await w.info(hexed("Open")))["address"] is None


@network()
async def test_changes_are_told_to_whoever_looked(nm, w):
    nm.network(b"Cafe")
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    told, w.tell, w.news.pause = [], lambda e: told.append(e), 0.05
    nm.network(b"One")
    await asyncio.sleep(0.15)
    assert told == []                               # nobody has asked
    await w.list()
    nm.network(b"Two"), nm.network(b"Three")
    await settled(lambda: told == [{"event": "wifi"}])
    nm.network(b"Four")
    await asyncio.sleep(0.15)
    assert len(told) == 1


# ---- networks that do not say their name
@pytest.mark.parametrize("kind, shown", [("wpa2", "password"), ("wpa3", "password"), ("open", "open"), ("company", "other")])
@network()
async def test_a_hidden_network_is_found_by_its_name(nm, w, kind, shown):
    nm.hidden[b"Secret"] = kind
    assert (await w.scan())["networks"] == []
    n = await w.find("Secret")
    assert (n["network"], n["name"], n["kind"], n["known"]) == (hexed("Secret"), "Secret", shown, False)


@network()
async def test_nobody_answers_to_that_name(nm, w):
    w.answer = 0.2
    assert await w.find("Nobody") is None
    assert await w.find("") is None and await w.find("é" * 17) is None              # no network can be called that


@network()
async def test_a_hidden_network_is_kept_as_one(nm, w):
    """Without the mark NetworkManager never asks for it again, so it would be gone after the next start."""
    nm.hidden[b"Secret"] = "wpa2"
    nm.network(b"Cafe", 50)
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    await w.find("Secret"), await w.find("Cafe")
    assert await w.connect(hexed("Secret"), "12345678") == "ok"
    assert next(iter(nm.connections.values())).settings["802-11-wireless"]["hidden"].value is True
    assert await w.connect(hexed("Cafe"), "12345678") == "ok"
    assert "hidden" not in list(nm.connections.values())[-1].settings["802-11-wireless"]


@network()
async def test_a_hidden_network_forgotten_while_typing_is_asked_again(nm, w):
    """A password takes minutes with a D-pad, and nobody hears from a hidden network in between."""
    nm.hidden[b"Secret"] = "wpa2"
    await w.find("Secret")
    nm.gone(next(iter(nm.aps)))
    await settled(lambda: not list(w.mirror.of("AccessPoint")))
    assert await w.connect(hexed("Secret"), "12345678") == "ok"


@network()
async def test_a_new_password_for_a_known_hidden_network(nm, w):
    old = nm.known(b"Secret", "old password")
    nm.connections[old].settings["802-11-wireless"]["hidden"] = Variant("b", True)
    nm.network(b"Secret", 50, "wpa2", "new password")
    await settled(lambda: len(list(w.mirror.of("AccessPoint"))) == 1)
    assert await w.connect(hexed("Secret"), "new password") == "ok"
    assert next(iter(nm.connections.values())).settings["802-11-wireless"]["hidden"].value is True


@network()
async def test_cancel_while_a_hidden_network_is_asked_again(nm, w):
    nm.hidden[b"Secret"] = "wpa2"
    await w.find("Secret")
    nm.gone(next(iter(nm.aps)))
    await settled(lambda: not list(w.mirror.of("AccessPoint")))
    del nm.hidden[b"Secret"]
    going = asyncio.create_task(w.connect(hexed("Secret"), "12345678"))
    await asyncio.sleep(0.1)
    await w.cancel()
    assert await going == "cancelled"
