# How 0.5's Music Player, TinyCloud and Warehouse behave

The reference for rebuilding three programs of the old launcher so that they look and act the same. It is read from the
source, so nobody needs the old code. Shared launcher rules (keys, footer, title bar, colours, list rows) are in
[classic-launcher.md](classic-launcher.md), sections 0 and 2; this file only repeats what these programs need.

Paths are in [clockworkpi/launcher](https://github.com/clockworkpi/launcher) (GPL-3), same commit as classic-launcher.md.
Short paths: `MP/` = `Menu/GameShell/97_Music Player/`, `TC/` = `Menu/GameShell/98_TinyCloud/`,
`WH/` = `Menu/GameShell/21_Warehouse/`, `U/` = `sys.py/UI/`, `cfg` = `sys.py/config.py`, `poller` = `sys.py/libs/MPD/poller.py`,
`icons` = `skin/default/sys.py/gameshell/icons/`.
Everything is from reading the source (nothing was run). "(inferred)" marks conclusions I could not read directly.
The code is Python 2. All positions are in pixels inside the 320x195 page area (it starts at y=25.5 on the 320x240 screen).
Page title (title bar text) and footer are listed per page. Footer order is [nav, Y, X, B, A] as in classic-launcher.md, so a
hint list `["Nav","Remove","RTA","Back","Play/Pause"]` means Y Remove, X RTA, B Back, A Play/Pause.

## 0. Pictures used

All are PNG files loaded by name from `icons` (a skin may override; missing ones fall back to the default skin,
U/skin_manager.py:132-149). The picture pool loads by file name without `.png` (U/icon_pool.py:216).

| Picture | Size | Used by | What it shows |
|---|---|---|---|
| `sys.png` | 18x36 | Music library rows | Two 18x18 frames stacked: frame 0 = folder, frame 1 = file (U/multi_icon_item.py:45) |
| `empty.png` | 56x70 | Music library, empty state | Empty-state picture |
| `heart.png` | 75x70 | Playlist, empty state | Heart |
| `tape.png` | 80x80 | Spectrum page | White cassette tape, made for a black background |
| `needwifi_bg.png` | 253x114 | TinyCloud, no Wi-Fi | Grey Wi-Fi symbol; text in the picture: "Please connect to a wifi network" and "Go to settings and select WI-FI" (underlined "settings" and "WI-FI") |
| `online.png` | 75x122 | TinyCloud, Wi-Fi up | Cloud with up and down arrows; text in the picture: "clockworkpi tiny cloud is online :)" |
| `ware.png` | 18x18 | Warehouse, source and folder rows | Warehouse symbol |
| `app.png` | 18x18 | Warehouse, installed game | App symbol |
| `appdling.png` | 18x18 | Warehouse, game not installed | App symbol, "not there yet" variant |
| `add.png` | 18x18 | Warehouse, "Add new warehouse..." | Plus |
| `blackheart.png`, `done.png` | 18x18 | Warehouse | Loaded but never drawn (WH:431-481, 679-707) |
| `rom_download.png` | 48x79 | Warehouse, dead page | Only used by `Aria2DownloadProcessPage`, which nothing creates (WH:302) |
| `sheep_bg.png`, `sheep_head.png`, `sheep_body.png` | 320x200, 69x66, 105x81 | nothing | Old spectrum background, code commented out (MP/mpd_spectrum_page.py:137-155) |
| Home icons `Music Player.png`, `TinyCloud.png`, `Warehouse.png` | 80x80 each | Home page | In `skin/default/Menu/GameShell/` |

Colours by skin key (default skin): Text 83,83,83; ReadOnlyText 130,130,130; Front 131,199,219; URL 51,166,255;
Line 169,169,169; TitleBg 228,228,228; Active 175,90,0; Disabled 204,204,204; White 255,255,255; Black 0,0,0.
Fonts used here: `notosanscjk12`, `notosanscjk15`, `varela13`, `varela15`, `varela18`, `varela22`, `veramono12`, `veramono20`
(files `NotoSansCJK-Regular.ttf`, `VarelaRound-Regular.ttf`, `VeraMono.ttf` in the skin's `truetype`).
In English `TrFont` returns the font named in the code; in any other language every font up to size 28 becomes
Noto Sans CJK of the same size (U/lang_manager.py, same rule as classic-launcher.md section 0).

## 1. Music Player (`MP/`)

The home entry is "Music Player" (folder `97_Music Player`). Four files hold the pages; the player is a thin remote control
for **MPD** (Music Player Daemon). The launcher does not decode or play audio itself.

### 1.1 Page flow

```
Home --A--> Play List --Right--> Music Library
                |  ^                  |
                |  +------B / Left----+
                +--X--> GameShell RTA (spectrum)
                |  ^                  |
                |  +--------B---------+
                +--B--> stops MPD, back to Home
```

| Page | Title bar text | File | Footer |
|---|---|---|---|
| Play List | "Play List" | play_list_page.py:63, pages.py:31 | Nav, Y Remove, X RTA, B Back, A Play/Pause |
| Music Library | "Music Library" | music_lib_list_page.py:84, pages.py:23 | Nav, Y (none), X Scan, B Back, A Add to Playlist |
| Spectrum | "GameShell RTA" | mpd_spectrum_page.py:80, pages.py:37 | Nav, B Back |

- Entering from Home pushes Home on the page stack and shows the Play List (`API`, MP/__init__.py:16-22). All three pages are
  built once when the launcher starts (`Init`, MP/__init__.py:9-14), not when the entry is opened.
- Right on the Play List pushes the Play List and shows the Library (play_list_page.py:274-278). Left or B on the Library goes back
  (music_lib_list_page.py:229-233). X on the Play List pushes the Spectrum page (289-293).
- Leaving a page back to the Play List calls its `OnReturnBackCb`: the list is read from MPD again and the old scroll
  offset is restored (play_list_page.py:250-252).

### 1.2 Talking to MPD

| Item | Value | Source |
|---|---|---|
| Client library | `python-mpd2` (`MPDClient(use_unicode=True)`) | poller:4, 22 |
| Address | Unix socket `/tmp/mpd.socket` | cfg:15, pages.py:14 |
| Port argument | "6600", passed but ignored for a socket path (inferred) | poller:16-19, 27 |
| Client timeout | `60*60*1000` (meant as ms, the library reads seconds, so effectively unlimited) | poller:23 |
| Connected | once, when the launcher starts, by `InitPoller` | pages.py:12-17, MP/__init__.py:10 |
| Poll interval | **850 ms**, a GLib timeout that runs for the whole life of the launcher, not only on the page. The code comment says 250 ms | play_list_page.py:121, 180 |
| Reconnect | A failed call disconnects, reconnects and retries once | poller:59-80 |

MPD commands, through `MPDPoller` (the poller name, then the MPD command):

| Poller method | MPD command | Used for |
|---|---|---|
| `poll()` | `status` | Every 850 ms and before a play. Fields read: `song`, `state`, `time` ("elapsed:total" in seconds) |
| `playlist()` | `playlistinfo` | Fill the Play List. Fields read: `title` (string or list), `file` |
| `listfiles(path)` | `lsinfo <path>` | Library page. Fields read: `directory`, `file` |
| `addfile(url)` | `add <file>` | A on a library file |
| `delete(pos)` | `delete <pos>` | Y on the Play List |
| `play(pos)` | `play <pos>`, `pause`, then `setvol 100` | A on the Play List (rules below) |
| `stop()` | `stop` | B or Menu on the Play List |

`ping`, `clear`, `next`, `previous`, `seek`, `update`, `random`, `repeat` and `consume` are never sent.
A `CommandError` from MPD returns `False` silently (poller:63-64); the callers mostly do not check it.

**When MPD is not running.** If the first connect fails when the launcher starts, `Poller` is set to `None` and **is never
retried** (pages.py:15-17). Then: the Play List and Library stay empty (they return early when `Poller == None`, play_list_page.py:88,
music_lib_list_page.py:105), the 850 ms timer does nothing, and Scan (X) cannot recover it. Y on the Play List calls
`Poller.delete` on `None` and raises (play_list_page.py:281); nothing catches it (inferred: the same kind of stall as bug 3 in
classic-launcher.md). A on the Library only does anything on a file row, and there are none.
If MPD dies while the launcher runs, a call that cannot reconnect raises `PollerError` out of the 850 ms timer. The timer
callback raises, so GLib removes it and the page stops updating (inferred). Nothing shows an error message in any case.

Where MPD and its files are set up is not in the launcher code. The tree gives (README.md:35-88, `.cpirc:12`):
- MPD is started at the first boot of a session with `mpd ~/.mpd.conf` (`.cpirc:12`). README tells the user to write
  `~/.mpd_cpi.conf` (a name mismatch).
- Config from the README: `music_directory "/home/cpi/music"`, `playlist_directory "/home/cpi/music/playlists"`,
  `db_file "/home/cpi/music/tag_cache"`, `state_file "/home/cpi/music/mpd_state"` (so the queue survives a restart),
  `bind_to_address "/tmp/mpd.socket"`, `auto_update "yes"`, `auto_update_depth "3"`, `user "cpi"`, an ALSA output named
  "My ALSA Device", and a **fifo** output `path "/tmp/mpd.fifo"`, `format "44100:16:2"`.
- The only supported way to put music on the device is over Wi-Fi: Samba share `music` (section 2), which is
  `/home/cpi/music` (inferred from the README directory list and the share name).

### 1.3 Shared list look (Play List and Library)

- Rows 30 high, full width 320, text `notosanscjk15`, colour `Text`. 1 px `Line` row separator at row y+29 across the full 320.
- Selector: rounded rectangle (radius 4), colour `Front`, at x=2, y=row+1, height 27, width 316, or 305 when the list needs
  a scroll bar (list taller than 195 px). Drawn under the text.
- Scroll bar: 7 px wide, radius 3, `Front`, at x=310, same sizing as classic-launcher.md section 0 (U/scroller.py:38-63);
  only when the list is taller than 195 px.
- Up and Down move one row, no wrap, one row at a time scrolling (U/page.py:570-591 and the page's own copies).
- Rows past y = 195 + 97 are skipped; rows above y = 0 are skipped (play_list_page.py:306-311).

### 1.4 Play List page

**Rows.** Built from `playlistinfo` (play_list_page.py:84-119). Text is the MPD `title` tag (several titles are joined with
" | "), else the file's base name, else "NoName". There is no artist or album. Text at x=7, no icon, vertically centred in the 30 px row.

**Playing row** (updated by the 850 ms timer and after every A): the song that MPD reports in `status.song` gets
- bold text (`ListItemLabel`, MP/list_item.py:36-48, 121-123). Bold also stays on while paused: any state except `stop` counts as playing (play_list_page.py:147-151).
- a progress line: 2 px thick, colour `Active` (175,90,0), at y = row+28, from x=0 to `320 * percent / 100`, where
  percent = `int(elapsed / total * 100)` from `status.time`. Only drawn when percent > 0 (MP/list_item.py:128-130).
  No text for the time on this page.
- The text colour does not change (the `Active` colour code for text is commented out, list_item.py:40-45).

**Buttons**

| Button | Action |
|---|---|
| Up, Down | Move the selector one row |
| A (or Start) | Play/pause logic below (play_list_page.py:237-248) |
| Y | `delete` the selected row, read the list again (play_list_page.py:280-284). No confirmation. One song at a time |
| X | Open the Spectrum page (shows Neighbor info from this page) |
| Right | Open the Music Library (no footer hint) |
| B or Menu | **Stop MPD** (`stop`), clear the cached name and time, go back to Home (play_list_page.py:255-263) |
| Left | Nothing |

**A rules** (poller:105-125), `pos` = selected row:
1. `status` has `song` and it is a different row than `pos`: `play pos`.
2. Same row and `state` is `play` or `pause`: `pause` (a toggle).
3. Same row and `state` is `stop`: `play pos`.
4. `status` has no `song`: `play pos`.
5. Always afterwards `setvol 100`, then the page reads `status` again and redraws.
So the "Play/Pause" label is true only for the row that is already current. There is no "next" key; MPD moves on to the next
queue entry by itself, and stops at the end of the queue (the page then shows no playing row).

**There is no "clear playlist" and no "add folder"**. Songs are added one by one from the Library (A on a file row).

**Empty state** (queue empty, or MPD not reachable): `heart.png` (75x70) centred at (160, 97.5), so its top-left is (123, 62);
below it the text "my favorite music", `varela18`, colour `Disabled` (204,204,204), centred on x=160 at y = 97.5 + 35 + 6 = about 138
(play_list_page.py:182-188, 298-301, U/icon_item.py:162-179). Footer stays as above. The selector is not drawn.

### 1.5 Music Library page

- Starts at MPD's root, `lsinfo "/"`, read once when the launcher starts (music_lib_list_page.py:172).
- Row: folder icon (`sys.png` frame 0) or file icon (frame 1), 18x18, centred at x=12, y=row+15; text at x=22 (music_lib_list_page.py:160-196,
  MP/list_item.py:81, 99-109). Row 0 is `[..]` (no icon) whenever you are inside a folder.
- Folder row text is the last part of its path; file row text is the file name **with** its extension (`os.path.basename`, so not the tag title).
  An entry with neither `directory` nor `file` (for example a stored MPD playlist) shows "NoName" and does nothing useful (lines 152-153, 215-216).
- Order: `sorted()` on the list of dicts under Python 2 (line 132). That puts folders first (fewer keys) in name order, then
  files in an order driven by their tag values (album first), not by file name (inferred from Python 2 dict ordering; I could not verify it).
  A rebuild should list folders first, then files, by name.
- **Bold text = the file is already in the Play List** (checked on every draw by path, play_list_page.py:162-165). No count; adding a
  file twice is allowed (MPD queues it twice).

| Button | Action |
|---|---|
| Up, Down | Move the selector one row |
| A (or Start) on a folder | Push its path on a small history, list it, selector to row 0 (lines 198-213) |
| A on `[..]` | Pop the history, list the parent (or "/" when it is empty), selector to row 0 |
| A on a file | `add <file>` to MPD and read the Play List again (no message, the text just turns bold) (lines 215-218) |
| X "Scan" | List the root again and select row 0 (lines 223-225). **Does not tell MPD to update its database** and does not clear the history |
| B, Menu or Left | Back to the Play List |
| Y, Right | Nothing |

- If MPD answers a `lsinfo` with an error, the list stays as it was (lines 108-111).
- **Empty state** (nothing listed): `empty.png` (56x70) centred at (160, 97.5), text "Please upload data over Wi-Fi", `varela22`,
  `Disabled`, centred below it at y about 138. At `varela22` the text is about 307 px wide (measured with the font, inferred), so it
  nearly fills the 320 px width (lines 183-190, 287-290).

### 1.6 Spectrum page "GameShell RTA" (mpd_spectrum_page.py)

A real-time analyser (RTA) drawn over the 320x195 area with a **black** background (`Black`, not the skin's white) (line 231-232).

**Static parts** (all `White` colour on black, `veramono12` unless said; (x,y) is the top-left corner):

| Part | Position | Notes |
|---|---|---|
| `tape.png` 80x80 | centred at (43,159), so top-left (3,119); it runs 4 px past the bottom and is cut | lines 157-161, 300-301 |
| "Time:" | (90,140) | |
| time text | (135,140) | `mm:ss-mm:ss` = elapsed, dash, total; `hh:mm:ss` for a part above 3600 s (strictly more than 3600). First text "00:00-00:00" (lines 178-181, 303-326) |
| "Title:" | (90,167) | |
| song title | window 180x18 at (135,165), `notosanscjk12` | Text is the playing row's text from the Play List. First text "Untitled" (lines 164-166, 337-350) |

Title text longer than 180 px scrolls left 1 px every 30 redraws; when its right edge reaches the window edge it jumps back to
the start (lines 340-348). The redraw rate is not fixed (see below), so the speed depends on the device (inferred, order of one pixel per second).
The name and time come from the Play List page (`_Neighbor`), which refreshes them every 850 ms, so these texts update at that rate.
They are cleared when B leaves the Play List.

**Bars** (lines 285-417):
- 26 bars: `bw` = 10 wide, `gap` = 2, pitch 12. `meterNum = int(320 / 12) = 26`; left margin = (320/12 - 26) * 12 / 2 + 2 = 6.
  Bar i is at x = 6 + 12*i, so the bars span x=6 to 316.
- Baseline y = 123 (195 - 72). Highest allowed top y = 0 (`margin_bottom` = 72, usable height 195 - 2 - 72 = 121).
  A bar is a filled `White` rectangle from y = 121 - value to the baseline + 2 (height value + 2).
- Peak cap: a 10x2 `White` rectangle at y = 121 - cap. The cap jumps up to the bar when the bar is higher, and falls 0.5 px per redraw.
- Each redraw the stored bar value is raised to the new value if higher, drawn, then lowered by 2 px (lines 388-417), so bars fall 2 px per redraw.

**Where the data comes from** (class `PIFI`, lines 31-73):
- File: FIFO `/tmp/mpd.fifo`, MPD's `fifo` audio output, format `44100:16:2` (signed 16-bit little-endian PCM, 2 channels, 44.1 kHz).
- Opened with `O_RDONLY | O_NONBLOCK` when the page is shown (`OnLoadCb`, lines 256-265) and closed on B. A reader thread
  (daemon) loops: read up to **1024 bytes** (512 int16 values, the two channels interleaved and treated as one stream), multiply by a
  Hann window, FFT, take the absolute values, split in two halves and add the first half to the reversed second half, keep
  the first 128 of the 256 results (`trim_by` 4), divide by 100. If a read returns nothing, the previous bytes are used again.
- Mapping to bars: `step = round(128 / 26) = 5`; bar i uses bin `int(logspace(0,1,26)[i] * 5)`, so bins 5 to 50 on a log scale
  (about 0.9 to 8.6 kHz if the stream is read as mono at 88.2 kHz, inferred).
- Per redraw: average with the previous bar values (50/50), then a 3 point moving average (the `+j-pivot` terms in `SgsSmooth` add up to zero) (lines 371-377, 234-254).
- Height: `value / 32768 * 123`, then **modulo 121** (so a loud bar wraps to a short one instead of stopping at the top). NaN or infinity becomes 0 (lines 379-386).
- Colour: `White` for bars and caps; DEOT uses `Text` (section 5).

**Refresh rate.** There is no timer. The reader thread draws the whole screen (`Screen.Draw` plus `SwapAndShow`) once per loop turn
(lines 205-228). With no new bytes the loop sleeps 10 ms (only before the very first data); after 20 empty turns in a row it closes and
reopens the FIFO. Because the old bytes are reused, the loop does not sleep once it has any data and runs as fast as drawing allows
(inferred: probably a few tens of frames per second on the device, one CPU core busy). When MPD is paused or stopped, the last
picture is re-analysed again and again, so the bars **freeze at the last picture** instead of falling (inferred from lines 55-56 and 391-392).
With no data ever read, only the static parts are drawn (lines 354-356).

**Buttons**: only B (or Menu): close the FIFO, stop the thread, return to the Play List (lines 267-282). The music keeps playing.
Nothing else works on this page (no seek, no volume).

### 1.7 What keeps playing, and volume

- MPD is a separate process; it keeps playing while the launcher shows any other page.
- Leaving the **Spectrum** or the **Library** keeps it playing. Leaving the **Play List** with B or Menu sends `stop`, so the music stops when you go back to Home. Nothing else (including starting a game) stops it (inferred).
- Volume in the player: there is no volume control on these pages. Every A on the Play List sets MPD's volume to 100 (`setvol 100`, poller:123). The
  loudness is set by the launcher's volume keys, which change the ALSA mixer (classic-launcher.md, "Volume keys, any page").

### 1.8 Empty states and errors

| Situation | What the user sees |
|---|---|
| MPD not running at launcher start | Play List: heart and "my favorite music". Library: `empty.png` and "Please upload data over Wi-Fi". Y raises an error. Never recovers until the launcher restarts |
| MPD running, queue empty | Heart picture |
| MPD running, no music in the library | Library "Please upload data over Wi-Fi" |
| FIFO file missing when the Spectrum opens | `os.open` raises `OSError`, which the code does not catch (it only catches `IOError`, lines 191-202); error (inferred) |
| Any MPD command rejected (bad index, bad path) | Nothing: it returns `False` and the screen is redrawn |
| Any dialog or message | None in this program. It never uses the message box |

## 2. TinyCloud (`TC/__init__.py`)

The home entry shows "Tiny Cloud" (folder `98_TinyCloud`, text translated by `TinyCloud=Tiny Cloud`). Title bar text: **"Tiny cloud"** (line 232).
Footer: Nav, B Back (line 19). It is one static page (`TinyCloudPage`) with no buttons except B or Menu, which go back (lines 180-184). It never scrolls.

### 2.1 Layout when Wi-Fi is connected

Drawn on a 320x195 white (`White`) surface. All text is `varela13`; (x,y) = top-left of the text; colours as named (lines 22, 124-145, 48-104).

| Text | x | y | Colour | Value |
|---|---|---|---|---|
| "ID:" | 15 | 11 | Text | fixed |
| "cpi" (first) | 36 | 11 | URL | fixed. See note below |
| "Key:" | 71 | 11 | Text | fixed |
| "cpi" (second) | 103 | 11 | URL | fixed |
| "For ssh and scp:" | 15 | 36 | Text | fixed |
| `ssh cpi@<IP>` | 15 | 54 | URL | `<IP>` is the Wi-Fi IPv4 |
| "For Windows network:" | 15 | 80 | Text | fixed |
| `\\<IP>\games` | 15 | 97 | URL | `<IP>` is the Wi-Fi IPv4 |
| `\\<IP>\music` | 15 | 115 | URL | `<IP>` is the Wi-Fi IPv4 |
| "Airplay:" | 15 | 140 | Text | fixed |
| hostname | 68 | 140 | URL | output of `hostname`, or "clockworkpi" if empty |
| "USB-Ethernet:" | 15 | 163 | Text | fixed |
| "192.168.10.1" | 112 | 163 | URL | fixed |

- The "cpi" label is drawn twice on purpose or by accident: once by the label loop at (36,11) and once explicitly at (103,11) (lines 197-203),
  so the line reads `ID: cpi   Key: cpi` (login `cpi`, password `cpi`; the page never says whether they are for ssh, Samba or both, inferred both).
- Picture `online.png` (75x122) centred at (266, 99), so top-left (229, 38) and bottom at 160 (lines 102-104, 170-176, 190-193). It carries its own
  words, "clockworkpi tiny cloud is online :)".
- The text widths (measured with the font, inferred) are: `ssh cpi@192.168.100.100` about 158 px, `\\192.168.100.100\games` about 163 px,
  so the text never reaches the picture (starts at x=229).

### 2.2 Layout without Wi-Fi

Only these are drawn (lines 205-213):
- "USB-Ethernet:" at (70, 163) and "192.168.10.1" at (167, 163) (the Wi-Fi positions plus 55 px).
- `needwifi_bg.png` (253x114) centred at (160, 97.5), so top-left (34, 40). Its own text says "Please connect to a wifi network / Go to settings and select WI-FI".
No ssh, Samba or AirPlay lines are shown, even though they would work over USB.

### 2.3 Where each value comes from

| Value | Source |
|---|---|
| Wi-Fi connected? | `is_wifi_connected_now()` (sys.py/libs/DBUS/__init__.py:92-108): wicd daemon over D-Bus, `CheckIfWirelessConnecting()` is false and `GetWirelessIP` and `GetCurrentNetwork` and signal strength are non-empty. False if wicd is not reachable |
| `<IP>` | `get_wifi_ip()` = wicd `GetWirelessIP('')` (DBUS:87-90). Failing the `validators.ip_address.ipv4` check puts "xxx.xxx.xxx.xxx" (lines 107-118). The check compares with `== False`, so a bad string probably still shows as it is; only a `None` or an exception gives "xxx.xxx.xxx.xxx" (inferred) |
| hostname | `commands.getstatusoutput("hostname")` (line 120) |
| Everything else | Text fixed in the code |

- The page is drawn **once** each time it is opened (`_DrawOnce`, reset in `OnLoadCb`, lines 43-46, 186-220). If Wi-Fi comes or goes while the page is
  open, the picture does not change. The wicd calls run every time the page is drawn, in the main thread.
- The wired USB address is not read; it is the constant "192.168.10.1".

### 2.4 Services the page assumes are running on 0.5

None of them is started or checked by the launcher, and **no configuration for any of them is in the reference tree**
(searched `launcher` and `launcher_deot` for `smb.conf`, `smbd`, `samba`, `shairport`, `sshd`, `192.168.10`: the only hits are in this page and
in `10_Settings/GateWay/__init__.py`, which treats `usb0` as the "USB Ethernet" gateway device, lines 105, 203-249).

| Service | What the page promises | Needed for it to be true |
|---|---|---|
| sshd | `ssh cpi@<IP>`, also `scp`; login `cpi` | OpenSSH server, user `cpi`, password `cpi` (inferred) |
| Samba (smbd) | Windows network paths `\\<IP>\games` and `\\<IP>\music`; login `cpi` | Two shares named `games` and `music`; paths are presumably `/home/cpi/games` and `/home/cpi/music` (README directory list; inferred) |
| shairport-sync | "Airplay:" and the device's hostname as the AirPlay name | AirPlay receiver with its name equal to the hostname (inferred) |
| USB Ethernet | "USB-Ethernet:" `192.168.10.1` | The device runs the `usb0` gadget link with that fixed address (inferred) |
| wicd | The Wi-Fi state and IP | wicd daemon on D-Bus (named in `sys.py/libs/DBUS`) |

The 0.5 image's real settings for these are not in this reference; they have to be taken from the image or defined anew.

## 3. Warehouse (`WH/__init__.py`)

The home entry "Warehouse" (folder `21_Warehouse`, in the `GameShell` menu). It is an online store of games from GitHub repositories
("warehouses"). Downloads run in a separate program, **aria2**, started by the session (`.xinitrc:5-7, 14-16`), and installing runs
in a second helper, `sys.py/appinstaller.py`. This page only asks them.

### 3.1 Where the data lives

| Thing | Value | Source |
|---|---|---|
| Default warehouse | title `github.com/clockworkpi/warehouse`, index `https://raw.githubusercontent.com/clockworkpi/warehouse/master/index.json`, type `source` | WH:556-560 |
| Local cache and install root | `~/aria2download/` = `/home/cpi/aria2download` (aria2 `dir`) | WH:100, aria2.conf |
| Cache file for a URL | `~/aria2download` + the part of the URL after `raw.githubusercontent.com` | WH:96-100 and many |
| Added warehouses | SQLite `warehouse.db`, table `warehouse(id, title, file, type)` | appinstaller.py:154-159 |
| Unused task list | SQLite `aria2tasks.db`, table `tasks(id, gid, title, file, type, status, totalLength, completedLength, fav)`; the INSERT is commented out (WH:881-890) so it stays empty | WH:593-604 |
| DB location | Relative to the working directory `sys.py/`. Both are created by `appinstaller.py` at session start (`init_sqlite3`) | WH:544-545, appinstaller.py:136-178 |
| Downloader settings | aria2 RPC on `localhost:6800`, `split=1`, `max-concurrent-downloads=100`, `max-tries=50`, `retry-wait=30`, `timeout=600`, `allow-overwrite=true`, session file `~/aria2download/aria.session.txt`, log `/tmp/aria.log` | aria2.conf, cfg:92 |
| RPC wrapper | `config.RPC` (`pyaria2_rpc`, methods `urlDownloading`, `addUri`, `getPercent`, `remove`, `tellStatus`, `getGlobalStat`). It is a git submodule that is **empty** in the reference tree, so its code is not read; the meanings below come from how they are used (inferred) | `.gitmodules`, cfg:5, 92 |
| Download icon in the title bar | The title bar shows the "downloading" frame when `getGlobalStat().numActive > 0` | U/title_bar.py:84-90 |

### 3.2 The JSON

Everything on this page is a JSON list the page downloads and caches. The page reads only these fields (WH:606-680, 829-923):

```
{ "list": [ { "title": "...",   // text shown, also the folder name of an installed game
              "file":  "https://raw.githubusercontent.com/<user>/<repo>/master/....",   // must contain raw.githubusercontent.com
              "type":  "source" | "dir" | "launcher" | "pico8" | "tic80",
              "shots": "https://raw.githubusercontent.com/..../preview.png"   // optional, games only
          } ] }
```

- `source` and `dir` rows open another JSON (same shape). `launcher`, `pico8` and `tic80` rows are games; `file` is the archive.
- The first file's real content is on GitHub and was not read here (only the fields the code uses are listed).
- URLs must contain `raw.githubusercontent.com`, because the local name is built by splitting on it (WH:96, 242).

### 3.3 Pages and what each shows

Window sizes: the list lives on its own surface of 320x196 (`240-24-20`, WH:538, 679-682) which is blitted into the 320x195 page area.
Title bar text and footers:

| Page | Title bar text | Footer | Source |
|---|---|---|---|
| Warehouse list, top level | "Warehouse" | Nav, Y Update, X Remove, B Back, A Select | WH:528, 986-1001 |
| Warehouse list, inside a warehouse (folders) | "Warehouse" | Nav, (Y, X blank), B Back, A Select | WH:1061-1063 |
| Warehouse list, games | "Warehouse" | Nav, Y Preview, X Remove, B Back, A Select | WH:1059-1060 |
| Loading a list (`LoadHousePage`) | "Warehouse" | Nav., B Back, A Cancel (only B works) | WH:60-61, 173-175 |
| Preview (`ImageDownloadProcessPage`) | "Preview" | Nav., B Back | WH:188-189, 724-727 |
| Confirm remove (`YesCancelConfirmPage`) | "Are you sure?" | Nav, B Cancel, A Yes | WH:709-714, U/yes_cancel_confirm_page.py:103 |
| Keyboard "Add warehouse" | "Enter warehouse addr" | Nav., Y Add, X ABC, B Backspace, A Enter | WH:716-722 |

(The first footer also shows X "Remove" on the predefined warehouse row, where X does nothing.)

**List rows** (`GameStoreListItem`, WH:431-524). 30 px high, full width 320, 1 px `Line` separator at row y+29.
- Name text `varela15` at x = 10 + 17 = 27, centred vertically, colour `Text`; **grey (`ReadOnlyText`, 130,130,130) when the item is "not here yet"** (see below).
- Left icon, 18x18 at x=4, centred vertically: `ware.png` for `source` and `dir`; `app.png` for an installed game, `appdling.png` for a game that is not installed (`launcher`, `pico8`, `tic80`); `add.png` for "Add new warehouse...".
- Right text (downloads only): "NN%" in `notosanscjk12`, right edge at 320 - 5, colour `Text`. Set every 500 ms for every game row from the aria2 download percent; empty when there is no download (WH:562-577, 999).
- Selector: `InfoPageSelector` rounded rectangle (radius 4), `Front`, at **x=0** (not 2), y=row+1, height 27, width 316, or 305 when a scroll bar is shown. Scroll bar and scrolling as in 1.3 (WH:1132-1164). It is drawn **under** the text.
- An empty list draws nothing. The selection index is **not** reset when the level changes; it is only clamped to the new list size (WH:347, 1054-1067).

**Top-level list** (stack level 1), in this order (WH:606-676):
1. The predefined warehouse (row 0).
2. Warehouses added by the user (`SELECT * FROM warehouse`, in id order).
3. Rows from `tasks` (always none).
4. "Add new warehouse..." (type `add_house`).

All warehouse rows (`source`) are never grey. "Add new warehouse..." is not grey. Games in a game list are grey unless their archive is already cached (below). Folder (`dir`) rows are grey until their JSON is cached.

### 3.4 Buttons on the list page (WH:1050-1126)

| Button | Top level | Inside a warehouse |
|---|---|---|
| Up, Down | Move one row, no wrap | same |
| A, Start | Open the warehouse (below) or start "Add new warehouse..." | Open a folder, or download or run a game (below) |
| B, Menu | Leave to Home (stops its 500 ms timer) | Go up one level (pops the list); the selector index is kept |
| Y "Update" | **Forget the cached lists** of that warehouse so they are fetched again (below) | Games only: "Preview" (below). Folders: nothing |
| X "Remove" | Remove the warehouse. Row 0 (predefined) cannot be removed: nothing happens | Games: remove the game. Folders: nothing |

**Open a warehouse or folder (A on `source` or `dir`)** (WH:839-862):
1. Cache file `~/aria2download/<path of file after raw.githubusercontent.com>` exists: read it as JSON, push `["list"]` as a new level, show it.
   On a read error: box "Open house failed " (a trailing space, as in the code).
2. It does not exist: the "Loading" page (`LoadHousePage`, below).

**Loading page** (WH:60-185): text "Loading", `varela18`, `Text`, at x = (320 - width)/2, y = (240-44)/2 = 98 (top-left, so it sits slightly above the middle).
It downloads the JSON with `pycurl` (class `Download`, `U/download.py`) into `/tmp/<file name>`, polled every 400 ms.
When it ends well, the file is copied to the cache path (folders created), parsed, `["list"]` is pushed on the stack, and the page goes back to the list,
which now shows the new level. If the JSON is broken, the page still goes back and no level is added (the error is swallowed, WH:104-111, 138-147).
If the download fails (not HTTP 200 or not 100 percent), the box "Fetch house failed" appears and the page stays until B (WH:148-153).
B cancels the download (WH:173-175, 157-171).

**A on a game** (WH:868-923):
- Not cached (archive file not at its cache path): ask aria2 whether this URL is already downloading (`urlDownloading`).
  If not, add the download with `addUri(file, options={"out": <path after raw.githubusercontent.com>})`: the row starts showing "NN%".
  If it is already downloading, box "Getting the game now" for 800 ms (the page blocks), then redraw the title bar.
- Cached and not grey, type `launcher`: run `~/aria2download/<dirs of the file>/<title>/<title>.sh` with the launcher's run path
  (`RunEXE`: box "Launching....", 1 s, then the script runs; WH:906-909, U/main_screen.py:603-609).
- `pico8`: if `/home/cpi/games/PICO-8/pico-8/pico8` exists run `/home/cpi/launcher/Menu/GameShell/50_PICO-8/PICO-8.sh`; otherwise box "Purchase pico8" for 800 ms (WH:911-919).
- `tic80`: run `/home/cpi/apps/Menu/51_TIC-80/TIC-80.sh` (no check, WH:921-923).

**Install.** Not by the page. When aria2 reports `onDownloadComplete`, `appinstaller.py` gets the task status and, **only on an ARM machine**, unpacks it (appinstaller.py:23-65, 83-104):
- `*.tar.gz` and anything not named `.p8.png` or `.tic`: `tar zxvf '<archive>' -C <folder of the archive>`. The archive must contain a folder named like the item's `title`, with a script `<title>.sh` inside.
- `*.p8.png`: copied to `~/.lexaloffle/pico-8/carts/`.
- `*.tic`: copied to `~/games/TIC-80/`.
- On `onDownloadError` it deletes the partial file and its `.aria2` file.

**How "installed" is decided.** Only by the archive's cache file existing: `FileExists(~/aria2download/<path>)` (WH:325-331, 874). The page never checks that the
unpacked folder exists (so a failed unpack still looks installed, and Run then points at a missing script).
Top-level rows: `source` is never grey; other rows with `"status": "complete"` are not grey (WH:332-338).

**Y "Update"** at the top level (`ResetHouse`, WH:736-761): for a `source` row, delete the cached index file (and its `.aria2` file) and every `*.json` one folder below its folder (the folder is `.../<user>/<repo>/master/`, WH:742-757).
Box "Done". The next A on that row downloads the list again. It updates only the **lists**: a game's archive is never downloaded again while it exists.
To get a new version of a game: X Remove, then A.

**Y "Preview"** (`PreviewGame`, WH:775-785): only on a game that has `shots`. Opens the Preview page (WH:188-299): "Loading" (`varela13`, `Text`) at ((320 - width)/2, 98), then downloads the picture to `/tmp`, polling every 300 ms (reads the half-written file while it arrives);
the picture is copied to the cache path and next time loaded straight from there (WH:214-236). It is drawn at its own size, centred at (160, 98) with no scaling. B goes back. A URL that does not contain `raw.githubusercontent.com` just stays on "Loading".

**X "Remove"** (WH:788-827, 1093-1106): opens the confirm page (text "Awaiting Input", `veramono20`, in a white box with a 1 px `Text` border, centred; the page's "Are you sure?" only appears in the title bar). A runs the removal, B cancels. Then the list is read again.
- `source`: `DELETE FROM warehouse WHERE file = '<url>'` (built with string formatting). Cached files are left on disk.
- Game: cancel a running aria2 download of it, delete the cached archive, its `.aria2` file, and the folder `<archive folder>/<title>` (`rmtree`). The PICO-8 or TIC-80 cart copies are not deleted.

**"Add new warehouse..."** (WH:864-867, 931-983): shows the on-screen keyboard (classic-launcher.md section 6) with the text **prefilled with `github.com/clockworkpi/warehouse`** (WH:721). Y finishes.
The text is trimmed; `http://`, `https://`, a trailing `.git` and a trailing `/` are removed. Then:
1. If a row with this `title` is already in `warehouse.db`, or the text contains `github.com/clockworkpi/warehouse`: box "Warehouse existed!".
2. If it does not start with `github.com` or does not have exactly three parts split by `/` (`github.com`, user, repo): box "Warehouse url error!".
3. Otherwise insert a row `title` = the text, `file` = `https://raw.githubusercontent.com/<user>/<repo>/master/index.json`, `type` = `source`, and show the new top-level list.
Only the `master` branch and the file name `index.json` are possible. The boxes have no timer: they stay until the next redraw.

### 3.5 Errors and timers

- Timers: 500 ms on the list (only while the page is open, removed on B at the top level), 400 ms on Loading, 300 ms on Preview.
- A failed read of the SQLite files prints to the console and the list just lacks those rows (WH:580-604).
- Network or aria2 failures show a message only for the list download ("Fetch house failed"). An aria2 that is not running probably raises in the 500 ms timer (inferred: `getPercent` is in the `pyaria2_rpc` code that was not read).
- There is no progress page for game downloads: the percent shows only at the right of the row, and the title bar's download symbol.

## 4. Bugs and surprises

**Music Player**
1. The MPD connection is made once at launcher start and never again. Start the launcher before MPD and the whole player stays empty, and Y on the Play List raises (pages.py:12-17, play_list_page.py:281).
2. The poll interval is 850 ms; the comment says 250 ms (play_list_page.py:121, 180). The poller also runs and polls MPD when the player is not on screen.
3. B or Menu on the Play List stops the music, so there is no way to leave the page and keep listening (play_list_page.py:255-258). The footer says "Back".
4. "Scan" only lists the root again. It does not ask MPD to update its database, and it does not clear the folder history, so the root can show a `[..]` row (music_lib_list_page.py:223-225).
5. Reloading the Play List (after Y, or after adding a song) puts all rows back at the top but keeps the selected index and the page's scroll counter, so the selected row can be off screen. `SyncScroll` runs only when returning from the Library (play_list_page.py:84-119, 250-252, 280-284).
6. A with a different row plays it; with the current row it toggles pause. "Play/Pause" is not the whole story. Every A also sets MPD volume to 100 (poller:123).
7. The library order depends on Python 2's ordering of dicts, so files are not in name order (music_lib_list_page.py:132, inferred). Entries that are not a folder or a file show "NoName".
8. The Spectrum draws from a worker thread while the main thread handles keys (mpd_spectrum_page.py:205-228). Without new data the bars freeze, the loop does not sleep and keeps the CPU busy (inferred). Bar heights wrap (modulo 121) when loud instead of clipping.
9. `os.open` of a missing FIFO raises `OSError` but only `IOError` is caught, and B on the Spectrum page when the thread never started does `None.join()` (mpd_spectrum_page.py:191-202, 276-278, inferred).
10. The progress percent divides by the song length: a stream with length 0 raises `ZeroDivisionError` in the 850 ms timer (play_list_page.py:154-159, inferred).
11. The Right key opens the Library but has no footer hint; Y on the Library and Left on the Play List do nothing.
12. `README.md` says `~/.mpd_cpi.conf`, `.cpirc` starts `mpd ~/.mpd.conf`. The poller default host is `/tmp/mpd/socket` while the config says `/tmp/mpd.socket`; the latter wins (poller:14, cfg:15).

**TinyCloud**
13. The page is drawn once per visit. Wi-Fi changes while it is open are not shown, and the page never shows the USB Ethernet, ssh, Samba or AirPlay info without Wi-Fi.
14. The user and password ("cpi") are drawn twice with a gap and have no explanation (TC:197-203). The IPv4 validity check cannot trigger on a bad string (TC:107-115, inferred).
15. Samba share names `games` and `music`, the AirPlay name and `192.168.10.1` are plain text; nothing checks them (TC:124-136).

**Warehouse**
16. `Aria2DownloadProcessPage` is never used and could not work (`@property` on the timer method, no picture size set) (WH:302-423). `blackheart.png` and `done.png` are loaded, never drawn.
17. "Installed" means "the archive is cached", not "the folder exists" (WH:325-331). A failed unpack looks installed. The unpack uses `tar zxvf` for every file that is not a `.p8.png` or `.tic` (appinstaller.py:45-56).
18. "Update" updates only the cached lists, not games. A game has to be removed and downloaded again to update (WH:736-761).
19. The scroll counter `_Scrolled_cnt` is never reset between levels. After scrolling and going up with B, a later return from Preview, Confirm or the keyboard shifts the list by the old offset (WH:1023-1048, 1128-1130). The selection index is also kept across levels (WH:347).
20. The footer is inconsistent at the folder level: after a fresh download it reads "Preview"/"Remove" (set in `OnReturnBackCb`), after a cached open it reads blank; the keys do nothing on folders either way (WH:1003-1015, 1061-1063). X shows "Remove" on the predefined row where it does nothing.
21. The remove and insert SQL is built with string formatting (WH:803, 954, 972), so a quote in a title breaks it.
22. The confirm page says "Awaiting Input" instead of a question; its real title "Are you sure?" shows only in the title bar (WH:713, U/yes_cancel_confirm_page.py:102).
23. Pycurl `Download` writes the file even when the transfer failed, and success needs the progress callback to have reached exactly 100 percent plus HTTP 200 (U/download.py:109-125). Two lists with the same file name share `/tmp/<name>` (inferred small risk).
24. Only GitHub and only the `master` branch are possible (WH:931-937). `pico8` and `tic80` run fixed paths and are not checked for the second kind (WH:911-923).
25. The 500 ms timer asks aria2 for every game row on the main thread (WH:562-577).

**Worth keeping**: the three-part page structure (Play List, Library, Spectrum), bold for "in the playlist", the progress line, 26 log-spaced bars with falling caps, the exact TinyCloud layout, grey-for-not-here rows, and the warehouse rules (GitHub raw, `master/index.json`, prefilled address).
**Worth fixing**: 1, 3, 4, 5, 7, 8, 9, 13, 17, 18, 19, 20, 22.

## 5. What differs in the D.E.O.T. edition (`launcher_deot`)

Same code in the three programs, apart from the points below. Folders are `95_Music Player`, `96_TinyCloud`, `21_Warehouse`.
Home labels come from `99_DEOT_English.ini`: "MUSIC", "CONNECT", "WAREHOUSE" (instead of "Music Player", "Tiny Cloud", "Warehouse"); "my favorite music" becomes "FAVOURITE MUSIC"; the "Launching...." box says "Projecting....". Default button layout is `snes` (cfg:24, 64).
All `launcher_deot` mpd, aria2, appinstaller, MPD socket and warehouse default URL values are the same.

**Skin** (`skin/DEOT/config.ini`, loaded because `cfg:47` uses `../skin/DEOT`):

| Key | D.E.O.T. | Classic |
|---|---|---|
| Text | #2A8C79 (42,140,121) | 83,83,83 |
| Front | #15463C (21,70,60) | 131,199,219 |
| Line | #15463C | 169,169,169 |
| TitleBg | #0B1016 (11,16,22) | 228,228,228 |
| White | #0B1016 (the "white" background is near black) | 255,255,255 |
| High, URL, ReadOnlyText, Active, Disabled, Black | unchanged (#33A6FF, #33A6FF, #828282, #AF5A00, #CCCCCC, #000000) | same |
| New key Inactive | 120,160,140 | none |

- Fonts for these pages are the same names (`varela*`, `veramono*`, `notosanscjk*`). The DEOT skin has its own copies of the truetype files. Footer and message box use the new font `Eurostile` (footer `Eurostile10`, message box `Eurostile20`); the DEOT language file counts as English, so no Noto Sans CJK swap happens (U/lang_manager.py DEOT copy, `TrFont` tests for "English.ini" in the file name).
- Skin pictures: `sys`, `empty`, `heart`, `tape`, `done`, `rom_download`, `needwifi_bg`, `online` exist in the DEOT skin with the **same pixel sizes** as classic. `add`, `ware`, `app`, `appdling`, `blackheart` are missing from the DEOT skin and come from the default skin. Home icon `Music Player.png` is 81x80 (others 80x80).

**Music Player**
- Spectrum: static texts and the bars and caps use `Text` (#2A8C79) instead of `White`; the background is still `Black`.
- Playing-row progress line uses `Text` instead of `Active` (95_Music Player/list_item.py:130).
- Scrolling is the DEOT page code: the list **wraps** (Up on the first row goes to the last, Down on the last goes to the first); holding a direction speeds up one row more for each repeat within 0.3 s, up to 5 rows (`SpeedScroll`, U/page.py DEOT copy); a list shorter than 6 rows stays at one row.
- New key **Backspace** (Shift + Menu, `keys_def.py:58`): toggles "page mode" with the box "Page Up/Down: ON" or "Page Up/Down: OFF". While it is ON, Right = down 5 rows and Left = up 5 rows on both lists; while OFF, Right on the Play List opens the Library and Left on the Library goes back (as before). On the Library, Left no longer goes back when mode is ON, B still does.
- Library: Left is back only when page mode is OFF.

**TinyCloud**: identical code (only trailing blank lines differ); looks different only through the colours and the skin's own `needwifi_bg.png` and `online.png` (same sizes).

**Warehouse**: same flow, same default warehouse. Differences: the list uses the shared wrap-around scrolling with speed-up; the page's own scroll functions are commented out; Right = down 5 rows and Left = up 5 rows **always** on this page (no mode switch); `_Scrolled_cnt` is no longer updated so bug 19 is gone, but the old scroll offset is no longer restored either (WH diff lines 1023-1048, 1119-1138). The scroll bar is a plain rectangle, not rounded, in `Line` colour (`U/scroller.py`).

**Session**: `.xinitrc` runs `~/launcher/aria2c` (a bundled ARM binary) instead of the system `aria2c`; `load.sh` plays a boot sound with `mplayer` (`/home/cpi/music/startup.mp3`) and sets `amixer sset 'Master' 50%`; the window manager is `twm`. These do not change the three programs' own behaviour.

## 6. Not determined

- The code of `config.RPC` (`pyaria2_rpc` is an empty submodule): the exact return values of `urlDownloading`, `addUri`, `getPercent`, and how a missing aria2 fails.
- The real content of the remote warehouse `index.json` files: only the fields the code reads are known.
- The MPD, Samba, shairport-sync and sshd configuration that 0.5's image really uses (none is in the tree; only the README's MPD config and the share and host names the TinyCloud page prints).
- The Spectrum's real refresh rate and title scroll speed on the device (needs a run); also the exact order of library files (Python 2 dict ordering).
- What happens to the launcher after an uncaught exception in a key handler or a GLib timer (inferred in section 1.2 and bug 1).
