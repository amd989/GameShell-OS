"""Stage 4b part 3: Warehouse without a screen (os/games/gsgames/warehouse.py): 0.5's warehouses of games on GitHub,
their lists, and the games installed, updated and removed without losing what the player saved."""
import http.server
import io
import json
import tarfile
import threading

import pytest

from gsgames import warehouse
from gsgames.fetch import Failed
from gsgames.warehouse import DEFAULT, OURS, THEMES, Item, Store

RAW = "https://raw.githubusercontent.com/"


@pytest.fixture
def store(tmp_path):
    (tmp_path / "data/games").mkdir(parents=True)
    known = tmp_path / "known.json"
    known.write_text(json.dumps({"Robo": "It needs Python 2, which Debian 13 does not have."}))
    return Store(tmp_path / "data", tmp_path / "home", known)


def game(title="Robo", kind="launcher", name=None):
    return Item(title, RAW + "clockworkpi/warehouse/master/GameJam%2019q4//" + title + "/file/" + (name or title + ".tar.gz"), kind)


def tgz(members):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return b.getvalue()


def archive(tmp_path, members, name="a.tar.gz"):
    f = tmp_path / name
    f.write_bytes(tgz(members))
    return f


# ---- warehouses
def test_clockworkpis_warehouse_comes_first_then_ours(store):
    assert store.houses() == [DEFAULT, OURS]
    assert OURS == Item("github.com/amd989/gameshell-warehouse", RAW + "amd989/gameshell-warehouse/master/index.json", "source")
    assert DEFAULT.file == RAW + "clockworkpi/warehouse/master/index.json" and DEFAULT.type == "source"


def test_a_warehouse_is_added_by_its_github_address(store):
    assert store.add_house("  https://github.com/a/b.git/ ") == ""
    assert store.houses()[2] == Item("github.com/a/b", RAW + "a/b/master/index.json", "source")
    assert Store(store.data, store.home, store.known_file).houses()[2].title == "github.com/a/b"     # kept


@pytest.mark.parametrize("text, says", [("gitlab.com/a/b", "Warehouse url error!"), ("github.com/a", "Warehouse url error!"),
                                        ("github.com/clockworkpi/warehouse", "Warehouse existed!"),
                                        ("https://github.com/amd989/gameshell-warehouse/", "Warehouse existed!")])
def test_a_wrong_or_known_address_is_refused(store, text, says):
    assert store.add_house(text) == says and store.houses() == [DEFAULT, OURS]


def test_an_added_warehouse_can_be_removed_but_not_the_built_in_ones(store):
    store.add_house("github.com/a/b")
    store.remove_house(store.houses()[2])
    store.remove_house(DEFAULT)
    store.remove_house(OURS)
    assert store.houses() == [DEFAULT, OURS]


def test_ours_added_by_hand_before_it_was_built_in_is_shown_once(store):
    store.added.parent.mkdir(parents=True)
    store.added.write_text(json.dumps([{"title": OURS.title, "file": OURS.file}, {"title": "github.com/a/b", "file": RAW + "a/b/master/index.json"}]))
    assert [h.title for h in store.houses()] == [DEFAULT.title, OURS.title, "github.com/a/b"]


# ---- lists
def test_a_list_is_cached_by_its_path(store):
    assert store.cached(game().file) == store.data / ("games/Warehouse/.lists/raw.githubusercontent.com/clockworkpi/warehouse/master/"
                                                      "GameJam 19q4/Robo/file/Robo.tar.gz")


def test_nothing_a_list_names_lands_on_the_record(store):
    assert store.cached("https://x/installed.json") != store.record
    assert store.cached("https://%s/installed.json" % warehouse.RAW) != store.record


def test_a_game_whose_name_leads_elsewhere_is_left_out(store):
    f = store.cached(DEFAULT.file)
    f.parent.mkdir(parents=True)
    rows = [{"title": "../PICO-8", "file": RAW + "a/Robo.tar.gz", "type": "launcher"},
            {"title": ".hidden", "file": RAW + "a/h.tar.gz", "type": "launcher"},
            {"title": "Bashrc", "file": RAW + "a/..%2F..%2F..%2F.bashrc", "type": "pico8"},
            {"title": "Cat", "file": RAW + "a/b%5Cc.tic", "type": "tic80"},
            {"title": "Robo", "file": RAW + "a/Robo.tar.gz", "type": "launcher"},
            {"title": "Cart", "file": RAW + "a/cart.p8.png", "type": "pico8"}]
    f.write_text(json.dumps({"list": rows}))
    assert [i.title for i in store.read(DEFAULT)] == ["Robo", "Cart"]


def test_a_list_is_read_from_its_cache(store):
    assert store.read(DEFAULT) is None
    f = store.cached(DEFAULT.file)
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"list": [{"title": "2019 GAME JAM", "file": RAW + "x/index.json", "type": "dir", "extra": 1}]}))
    assert store.read(DEFAULT) == [Item("2019 GAME JAM", RAW + "x/index.json", "dir")]


def test_a_broken_list_is_an_error(store):
    f = store.cached(DEFAULT.file)
    f.parent.mkdir(parents=True)
    f.write_text("{")
    with pytest.raises(ValueError):
        store.read(DEFAULT)


def test_update_forgets_the_lists_of_a_house(store):
    top = store.cached(DEFAULT.file)
    inner = top.parent / "GameJam 19q4/index.json"
    shot = top.parent / "GameJam 19q4/Robo/shots/Robo.png"
    for f in (top, inner, shot):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("{}")
    store.forget(DEFAULT)
    assert not top.exists() and not inner.exists() and shot.exists()


# ---- games
def test_installed_means_the_folder_is_there(store):
    g = game()
    store.cached(g.file).parent.mkdir(parents=True)
    store.cached(g.file).write_bytes(b"archive")
    assert not store.installed(g)
    store.folder(g).mkdir(parents=True)
    assert store.installed(g)


def test_a_game_is_installed_from_its_archive(store, tmp_path):
    g = game()
    a = archive(tmp_path, {"Robo/Robo.love": b"love", "Robo/Robo.sh": b"love Robo.love\n"})
    store.install(g, a, {"etag": "1", "size": 10})
    assert (store.folder(g) / "Robo.love").read_bytes() == b"love" and store.installed(g) and not a.exists()
    assert not store.changed(g, {"etag": "1", "size": 10})


def test_macs_leftovers_are_left_out(store, tmp_path):
    g = game("Robosses")
    a = archive(tmp_path, {"Robosses/._Robosses": b"x", "Robosses/Robosses/main.py": b"m", "Robosses/Robosses/._main.py": b"x",
                           "Robosses/Robosses/.DS_Store": b"x"})
    store.install(g, a, {"etag": "1"})
    assert sorted(p.name for p in store.folder(g).iterdir()) == ["main.py"]       # the game, not a folder deeper


def test_an_update_does_not_keep_macs_leftovers(store, tmp_path):
    g = game()
    store.folder(g).mkdir(parents=True)
    (store.folder(g) / "._Robo.love").write_bytes(b"x")
    (store.folder(g) / "save.dat").write_bytes(b"s")
    store.install(g, archive(tmp_path, {"Robo/Robo.love": b"love"}), {"etag": "2"})
    assert sorted(p.name for p in store.folder(g).iterdir()) == ["Robo.love", "save.dat"]


def test_a_bad_archive_installs_nothing(store, tmp_path):
    g = game()
    store.folder(g).mkdir(parents=True)
    (store.folder(g) / "save.dat").write_bytes(b"mine")
    with pytest.raises(ValueError):
        store.install(g, archive(tmp_path, {"Robo/ok": b"1", "../evil": b"e"}), {})
    assert (store.folder(g) / "save.dat").read_bytes() == b"mine" and not (tmp_path / "data/games/evil").exists()
    assert [p.name for p in store.root.iterdir() if p.name.startswith(".Robo")] == []


def test_update_keeps_the_players_files(store, tmp_path):
    g = game()
    store.install(g, archive(tmp_path, {"Robo/Robo.love": b"v1"}), {"etag": "1"})
    (store.folder(g) / "save.dat").write_bytes(b"mine")
    store.install(g, archive(tmp_path, {"Robo/Robo.love": b"v2"}), {"etag": "2"})
    assert (store.folder(g) / "Robo.love").read_bytes() == b"v2" and (store.folder(g) / "save.dat").read_bytes() == b"mine"
    assert (store.root / ".Trash/Robo/Robo.love").read_bytes() == b"v1"


def test_remove_puts_the_game_in_the_trash(store, tmp_path):
    g = game()
    store.install(g, archive(tmp_path, {"Robo/Robo.love": b"v1"}), {})
    store.remove(g)
    assert not store.installed(g) and (store.root / ".Trash/Robo/Robo.love").exists()


def test_a_changed_archive_is_seen(store, tmp_path):
    g = game()
    store.install(g, archive(tmp_path, {"Robo/Robo.love": b"v1"}), {"etag": "1", "size": 5})
    assert store.changed(g, {"etag": "2", "size": 5}) and store.changed(g, {"etag": "1", "size": 6})
    assert not store.changed(g, {"etag": "1", "size": 5}) and not store.changed(game("Other"), {"etag": "9"})


def test_pico8_and_tic80_carts_go_where_0_5_put_them(store, tmp_path):
    p8, tic = game("du-pk", "pico8", "du-pk.p8.png"), game("Cat", "tic80", "robot_finally02.tic")
    for g in (p8, tic):
        f = tmp_path / "cart"
        f.write_bytes(b"cart")
        store.install(g, f, {})
    assert (store.home / ".lexaloffle/pico-8/carts/du-pk.p8.png").exists() and (store.data / "games/TIC-80/robot_finally02.tic").exists()
    assert store.installed(p8) and store.installed(tic)
    store.remove(p8)
    assert not store.installed(p8)


def test_known_games_say_why_they_do_not_run(store):
    assert store.known(game("Robo")).startswith("It needs Python 2") and store.known(game("Omamori")) == ""


# ---- downloads
class Server:
    """Answers a doubled slash with a 307 to the single one, as GitHub does today."""
    def __init__(self, body, short=False):
        class H(http.server.BaseHTTPRequestHandler):
            def answer(self, with_body):
                if "//" in self.path[1:]:
                    self.send_response(307)
                    self.send_header("Location", self.path.replace("//", "/"))
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(body) * (10 if short else 1)))     # short: the rest never comes
                self.send_header("ETag", '"abc"')
                self.end_headers()
                if with_body:
                    self.wfile.write(body)

            def do_GET(self):
                self.answer(True)

            def do_HEAD(self):
                self.answer(False)

            def log_message(self, *a):
                pass
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = "http://127.0.0.1:%d" % self.httpd.server_port


@pytest.fixture
def served():
    s = Server(b'{"list": []}')
    yield s
    s.httpd.shutdown()


def test_lists_follow_redirects(served, tmp_path):
    seen = []
    headers = warehouse.get(served.url + "/a//b/index.json", tmp_path / "x/index.json", lambda d, t: seen.append((d, t)), threading.Event())
    assert (tmp_path / "x/index.json").read_bytes() == b'{"list": []}' and headers == {"etag": '"abc"', "size": 12}
    assert seen[-1] == (12, 12)
    assert warehouse.head(served.url + "/a//b/index.json") == headers


def test_no_network_is_said(tmp_path):
    with pytest.raises(Failed):
        warehouse.get("http://127.0.0.1:9/none", tmp_path / "x", lambda d, t: None, threading.Event())
    assert not (tmp_path / "x").exists()


def test_a_download_cut_short_is_not_whole(tmp_path):
    s = Server(b"0123456789", short=True)
    try:
        with pytest.raises(Failed):
            warehouse.get(s.url + "/Robo.tar.gz", tmp_path / "Robo.tar.gz", lambda d, t: None, threading.Event())
    finally:
        s.httpd.shutdown()
    assert not (tmp_path / "Robo.tar.gz").exists()


def test_a_download_with_nowhere_to_go_says_so(served, tmp_path):
    (tmp_path / "file").write_text("not a folder")
    with pytest.raises(Failed):
        warehouse.get(served.url + "/index.json", tmp_path / "file/x/index.json", lambda d, t: None, threading.Event())


# ---- themes
def theme(folder="", pictures=(), title="Kawaii"):
    return Item(title, "https://codeload.github.com/a/kawaii/tar.gz/0123abc", "theme", "", folder, tuple(pictures))


def themed(tmp_path, below="kawaii-0123abc/", **more):
    """An archive as GitHub makes it: everything in one folder named after the repository and the version."""
    files = {"config.ini": b"[Colors]\n", "Menu/GameShell/Connect.png": b"cloud", "sys.py/gameshell/icons/sys.png": b"sys"} | more
    return archive(tmp_path, {below + name: data for name, data in files.items()})


def test_the_list_of_themes_lies_beside_our_warehouse():
    assert THEMES == Item("Themes", RAW + "amd989/gameshell-warehouse/master/themes.json", "themes")


def test_a_theme_in_a_list_says_where_it_is_and_which_pictures_it_has(store):
    f = store.cached(THEMES.file)
    f.parent.mkdir(parents=True)
    row = {"title": "Kawaii", "type": "theme", "file": theme().file, "folder": "kawaii", "pictures": {"Menu/GameShell/TinyCloud.png": "Menu/GameShell/Connect.png"}}
    f.write_text(json.dumps({"list": [row, row | {"title": "../games"}, row | {"title": ".hidden"}]}))
    assert store.read(THEMES) == [theme("kawaii", [("Menu/GameShell/TinyCloud.png", "Menu/GameShell/Connect.png")])]
    f.write_text(json.dumps({"list": [row | {"author": "jigglycrumb"}]}))
    assert store.read(THEMES)[0].author == "jigglycrumb"
    f.write_text(json.dumps({"list": [row | {"pictures": ["x"]}]}))
    with pytest.raises(ValueError):
        store.read(THEMES)


def test_a_theme_goes_into_skins_without_what_a_theme_does_not_need(store, tmp_path):
    a = themed(tmp_path, **{"install.sh": b"rm", "big.sketch": b"0", "truetype/NotoSansCJK-Regular.ttf": b"0", "truetype/VeraMono.ttf": b"f", "Menu/.DS_Store": b"0"})
    store.install(theme(), a, {"etag": "1", "size": 1})
    to = store.data / "skins/Kawaii"
    assert store.where(theme()) == to and store.installed(theme()) and not a.exists()
    assert sorted(f.relative_to(to).as_posix() for f in to.rglob("*") if f.is_file()) == [
        "Menu/GameShell/Connect.png", "config.ini", "sys.py/gameshell/icons/sys.png", "truetype/VeraMono.ttf"]
    assert [d.name for d in (store.data / "skins").iterdir()] == ["Kawaii"]


def test_a_file_whose_name_the_card_cannot_keep_is_left_out(store, tmp_path):
    a = themed(tmp_path, **{"Menu/GameShell/GameSH>.png": b"x", "Menu/What?/a.png": b"x"})
    store.install(theme(), a, {})
    assert [f.name for f in (store.data / "skins/Kawaii/Menu").rglob("*")] == ["GameShell", "Connect.png"]


def test_a_theme_in_a_folder_of_its_archive(store, tmp_path):
    a = themed(tmp_path, "gameshell-skin-kawaii-0123abc/kawaii/")
    store.install(theme("kawaii"), a, {})
    assert (store.data / "skins/Kawaii/config.ini").is_file()


def test_a_themes_pictures_get_the_names_our_menu_looks_for(store, tmp_path):
    menu = "Menu/GameShell/"
    a = themed(tmp_path, **{menu + "Pcsx.png": b"ps", menu + "A.png": b"a", menu + "B.png": b"b"})
    store.install(theme("", [(menu + "TinyCloud.png", menu + "Connect.png"), (menu + "New/Cloud.png", menu + "Connect.png"),
                             (menu + "PCSX.png", menu + "Pcsx.png"), (menu + "A.png", menu + "B.png"), (menu + "B.png", menu + "A.png"),
                             (menu + "None.png", menu + "Missing.png")]), a, {})
    to = store.data / "skins/Kawaii/Menu/GameShell"
    assert (to / "TinyCloud.png").read_bytes() == (to / "New/Cloud.png").read_bytes() == b"cloud"
    assert "PCSX.png" in [f.name for f in to.iterdir()] and (to / "PCSX.png").read_bytes() == b"ps"      # its very name: the card does not tell PCSX from Pcsx
    assert (to / "A.png").read_bytes() == b"b" and (to / "B.png").read_bytes() == b"a" and not (to / "None.png").exists()


def test_a_theme_writes_and_reads_nothing_elsewhere(store, tmp_path):
    (tmp_path / "data/secret").write_text("secret")
    a = themed(tmp_path, **{"Menu/../../../evil": b"x"})
    store.install(theme("", [("../evil", "config.ini"), ("/evil", "config.ini"), ("Menu/x.png", "../../secret"), ("", "config.ini")]), a, {})
    assert not (store.data / "skins/evil").exists() and not (store.data / "evil").exists() and not (store.data / "skins/Kawaii/Menu/x.png").exists()


@pytest.mark.parametrize("what", ["broken", "no theme"])
def test_what_is_not_a_theme_changes_nothing(store, tmp_path, what):
    a = themed(tmp_path, "x/other/")
    if what == "broken":
        a.write_bytes(a.read_bytes()[:60])
    with pytest.raises(ValueError):
        store.install(theme(), a, {})
    assert not list((store.data / "skins").iterdir())


def test_a_removed_theme_goes_to_trash(store, tmp_path):
    store.install(theme(), themed(tmp_path), {})
    store.remove(theme())
    assert not store.installed(theme()) and (store.data / "skins/.Trash/Kawaii/config.ini").is_file()
