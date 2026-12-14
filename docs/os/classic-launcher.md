# How 0.5's launcher behaves

The reference for the new launcher: what the old one shows and does, read from its source. What the new one does
differently on purpose is in the stage 3 plan, "Decisions".

Paths are in [clockworkpi/launcher](https://github.com/clockworkpi/launcher) (GPL-3), commit e15f615.
Short paths: `S/` = `Menu/GameShell/10_Settings/`, `U/` = `sys.py/UI/`, `run` = `sys.py/run.py`, `cfg` = `sys.py/config.py`.
Everything is from reading the source (nothing was run). "Inferred" marks conclusions I could not read directly. The default language is English; the strings below are the result after `sys.py/langs/00_English.ini`.

## 0. Shared rules

**Keys** (U/keys_def.py:29-56; default layout `xbox`, file `sys.py/.buttonslayout`)

| Constant | xbox | snes | Other fixed keys |
|---|---|---|---|
| X | u | i | Up/Down/Left/Right = arrows, Menu = Escape |
| Y | i | u | Select = Space, Start = Return |
| A | j | k | LK1 = h, LK5 = l |
| B | k | j | Volume = keypad plus / keypad minus (run:427,438) |

- "A" below means `IsKeyStartOrA` (Start or A). "B" means `IsKeyMenuOrB` (Menu or B) (keys_def.py:81-85).
- Key repeat about 247 ms delay, 148 ms interval (run:648, DT about 33 ms from U/constants.py:32).
- `q` on any keyboard quits the launcher (run:418); `t` draws "Launching...." (U/main_screen.py:629). Up Up Down Down Left Left Right Right A B (letters j, k) opens a credits screen (run:283).

**`_FootMsg` order is [nav, Y, X, B, A]** (U/foot_bar.py:138-146). An empty string hides the hint. Drawn from the right edge: B rightmost, then A, Y, X (foot_bar.py:176-186), so it reads X, Y, A, B left to right. Font veramono10, 18x18 icons, 5 px gaps. `footbar.png` frames: nav, x, y, a, b, select.

**Screen geometry**

| Item | Value | Source |
|---|---|---|
| Screen | 320x240 (640x480 framebuffer is scaled x2) | cfg:81-90, U/util_funcs.py:112 |
| Title bar | 24.5 high, title varela16 at x=3, clock HH:MM varela12 right minus 3, `TitleBg` fill, `Line` under | U/title_bar.py:323-381 |
| Foot bar | 20.5 high, `White` fill, `Line` on top | foot_bar.py:149-192 |
| Page area | 320x195, starts at y=25.5 | main_screen.py:131-133 |
| List row | 30 high, so 6.5 rows are visible | everywhere except About |
| Row separator | 1 px `Line` at row y+29 | U/info_page_list_item.py:59 |
| Label | x=10 (Settings list 16, Time 22, Wi-Fi 36, Bluetooth 12), centred vertically | |
| Value at right | right edge minus 5 (InfoPageListItem:54), minus 10 (local PageListItem) | |
| Selector | rounded rect radius 4, `Front`, x=2, y=row+1, h=27, width 316, or 305 when the list scrolls | U/info_page_selector.py:22-29 |
| Tick `done.png` | 18x18 at x=290, row y+5; active row label also bold | S/Skins/__init__.py:62-66 |

- Scroll bar: U/scroller.py. Width 7, radius 3, `Front`, no track. Height = (195/total)*195 - 4, minimum 6. Offset = (selected/count)*(free travel), so it never reaches the bottom. At x=310 (right) normally, at x=2 (left) for Wi-Fi, Notification, Cores and Bluetooth.
- List scrolling moves one row at a time when the selected row would leave the area; no wrap (U/page.py:570-591).
- Colours (U/skin_manager.py:97-107; default skin has no config.ini): High and URL 51,166,255; Text 83,83,83; ReadOnlyText 130,130,130; Front 131,199,219; Line 169,169,169; TitleBg 228,228,228; Active 175,90,0; Disabled 204,204,204; White; Black. Unknown key = red.
- Fonts: varela 10-28, 34, 40, 120; veramono 10-25; notosansmono and notosanscjk 10-27 (skin_manager.py:77-91). In any language except English, `TrFont` swaps every font up to 28 for Noto Sans CJK of the same size (U/lang_manager.py:99-106).

**Message box** (`_Screen._MsgBox`, main_screen.py:36-119): centred in the page area, veramono20, `Text` colour, word wrap at 280 px, padding 5, `White` fill, 1 px `Black` border. No buttons and no timer of its own.

**Confirm pages**

| File | Text | Footer | Keys |
|---|---|---|---|
| U/confirm_page.py | "Confirm?" veramono20, `White` box, 1 px `Text` border, padding 10, centred; drawn over the old page without clearing | Nav, B Cancel, A Yes | Base: Menu **or A** goes back (121), likely a slip; every Settings subclass overrides it |
| U/delete_confirm_page.py | "Confirm Delete ?" | same | B back; A moves file to trash, "Deleting..." 300 ms; "Already existed" or "Error" |
| U/yes_cancel_confirm_page.py | "Awaiting Input" | same | B back; A, X, Y run optional callbacks, then back |

## 1. Settings list
Title "Setting List" (S/pages.py:12). Footer: Nav, B Back, A Enter (S/list_page.py:28). Font varela15. Up/Down, A opens, B back. **No icons**: the first field of each entry is empty (list_page.py:54-72) and ListItem draws text only (S/list_item.py:48-53).

| # | Folder | Row text | Page title |
|---|---|---|---|
| 1 | Airplane | Airplane Mode | Airplane Mode |
| 2 | PowerOptions | Power Options | Power Options |
| 3 | Wifi | Wi-Fi | Scan wifi |
| 4 | Bluetooth | Bluetooth | Bluetooth |
| 5 | Sound | Sound  Volume (two spaces) | Sound Volume key, shows "Sound  Volume" |
| 6 | Brightness | BackLight Brightness | Brightness |
| 7 | Storage | Storage (label empty, folder name used) | Storage |
| 8 | Time | Timezone | Timezone Selection |
| 9 | Languages | Languages | Languages |
| 10 | Notification | Notification | Notify |
| 11 | Update | Update Launcher | Update Launcher |
| 12 | Cores | Retroarch cores manager | Retroarch cores manager |
| 13 | About | About | About |
| 14 | PowerOFF | Power OFF | Power OFF |
| 15 | ButtonsLayout | Buttons Layout | Buttons Layout |
| 16 | Skins | Theme Manager | Skin selection |
| 17 | LauncherGo | Switch to LauncherGo | Switch To LauncherGo |
| 18 | Lima | GPU Driver Switch | GPU Driver Switch |
| 19 | GateWay | Network gateway switch | Gateway switch |

A row is left out if its folder is missing (93). Every page is imported and initialised at launcher start with no try/except (94-98), so one page that fails (for example no BlueZ or no zoneinfo folder) can stop the whole launcher.

## 2. Pages

### Airplane (S/Airplane/__init__.py)
- Footer: Nav, X Rescue, B Back, A Toggle (26). No list: a picture with a speech bubble.
- Layout: bubble `DialogBoxs.png` 134x93 frames, top-left (145,23); device `GS.png` 72x95 centred (98,118); antenna `airwire.png` 5x43 centred x=80, y=50 raised or 93 lowered (182-186, 234-243).
- Bubble texts are in the image (never translated): 0 "Master, Wi-Fi device is ON", 1 "Master, Wi-Fi device is OFF", 2 "YES!Master Turn ON Wi-Fi device", 3 "YES!Master Turn OFF Wi-Fi device".
- State: `sudo rfkill list | grep yes`. Any "yes" means airplane mode is on (179).
- A: antenna moves 43 px, sine easing, about 31 frames at 40 ms, then `sudo rfkill block all` or `unblock all` (124-150). Bubble stays on frame 2 or 3 until the page is reopened.
- X: always `rfkill unblock all`, box "Turning On" for 1 s (168-172, 223-228). The picture is not updated afterwards.
- Title bar Wi-Fi icon becomes an airplane (frame 5). The launcher stores nothing itself.

### PowerOptions: see section 3.

### Sound (S/Sound/sound_page.py)
- Footer Nav, B Back, A Enter (107), but A does nothing. Right = up, Left = down.
- `vol.png` 192x173 knob centred (160,97), pointer `scale.png` 82x63 frames (9) centred at the same point. No number.
- 9 segments (35): 0-20, 21-40, 41-50, 51-60, 61-70, 71-85, 86-90, 91-95, 96-100. The page sets the middle of the segment (73,85): 10, 30, 45, 55, 65, 78, 88, 93, 98. Lowest is 10, not mute.
- Stored only in the default ALSA mixer (142). Mixer error: printed, pointer at 0.

### Volume keys, any page (U/above_all_patch.py:69-134, run:427-449)
- Plus: next segment, middle value. Minus: previous segment, **lower bound**: 0, 21, 41, 51, 61, 71, 86, 91. So only the minus key reaches 0.
- Overlay: one bar per level (1 to 9), each 10x40, x = 80 + i*20, y = 80 in the page area, `Front`, radius 3. The gauge in the base class (50x120) is not used. The overlay stays until something redraws the page.

### Brightness (S/Brightness/brightness_page.py)
- Same footer; A does nothing. Left/Right. Values **1 to 9**, step 1, no wrap (63, 73).
- `light.png` 179x153 centred (160,108), pointer centred (160,97), frame = value - 1.
- Reads and writes `/proc/driver/backlight` (cfg:11). Read failure = 0. The launcher never saves it to a file.

### Storage (S/Storage/__init__.py)
- Footer Nav., B Back.
- `icon_sd.png` 96x73 centred (160,87); below it "%.1fGB of %.1fGB Used" varela15; on it "NN%" varela25 colour `High` at (132,67) and "Free" varela13 at (142,97). The percentage is **free** space; the bar shows **used** space.
- Bar 170x17 centred (160,165), radius 5, track `Line`, fill `Front`; fill is capped at 90% (96).
- Only `/`. Measured once at launcher start, not on entry (50, 79). "Free" and "Used" are not translated.

### Time (S/Time/timezone_lib_list_page.py)
- Footer Nav, B Back, A Select. Font notosanscjk15. Up/Down 1, Left/Right 5 rows (247-255).
- Browses `/usr/share/zoneinfo/posix`, sorted by path. `sys.png` frame 0 folder, frame 1 file, icon centre x=12. First row "[..]" inside a folder.
- A on a folder enters; on a file runs `sudo cp <file> /etc/localtime` (219). **No message, no tick, current zone never shown.**
- B leaves the page from any depth; the folder is remembered.
- Empty list: `empty.png` and "No timezones found on system!" varela22 `Disabled`. A missing folder raises an error at start instead.

### Languages (S/Languages/__init__.py)
- Footer Nav, B Back, A Select. notosanscjk15. Rows from `sys.py/langs/*.ini`, name after "_": English, 日本語, 한국어, 简体中文, 繁体中文, Spanish, French, Deutsch, Bulgarian, Russian. Tick + bold on the active one.
- A on a new one: writes the file name (such as `00_English.ini`) to `sys.py/.lang`, box "Applying...", about 1 s, launcher restarts (193-204). A on the active one: nothing.

### Notification (S/Notification/__init__.py)
- Footer Nav, B Back, A Toggle. varela13, label x=20, selector x=11, width 306, scroll bar on the left.
- Rows: files in `sys.py/gsnotify/Jobs/` ending .sh .lsp .lua .bin .py .js (98). Text = `<name>.alias` content, else file name. Shipped: "Low Battery".
- On = executable bit: text `Text` + tick. Off: text `ReadOnlyText`, no tick (54-73).
- A: "Applying..." 638 ms, then `chmod +x` or `-x`. There is no global on/off here, although the daemon has one (section 8).

### Update (S/Update/__init__.py)
- Footer Nav, X Check Update, B Back. One row: "Version" / "stable 1.25" (cfg:19), varela15 + varela12. No selector.
- X without Wi-Fi: "Please Check your Wi-Fi connection". With Wi-Fi: "Checking update...", GET `https://raw.githubusercontent.com/clockworkpi/CPI/master/launcher_ver0.4.json`, TLS not verified, 8 s timeout (218).

| Reply | Result |
|---|---|
| error, not 200, bad JSON | "Checking update failed" |
| version + updatepath + md5sum, version differs | page "Update Confirm", "Confirm Update to X ?" |
| same, version equal | silent redraw, **no message** |
| gitversion differs from `git rev-parse --short HEAD` | "Update to X ?" |
| gitversion equal | "Launcher is up to date", 765 ms |

- Confirm A, git: `/home/cpi/launcher/update.sh <version>` (git pull, `reset --hard`, submodules, ~/apps/Menu pull, restart). Local edits are lost.
- Confirm A, archive: page "Downloading" (`rom_download.png`, 170x17 bar: track `TitleBg`, fill `Front`, minimum 10%), to `/tmp`, MD5 check, extracts `.tar.gz` into `/home/cpi/`, restarts. Failure: "Download failed". Bad URL or folder: "Invaid" (typo, 85). No Wi-Fi: `needwifi_bg.png`.

### Cores (S/Cores/__init__.py)
- Footer Nav, Y Del, X Scan, B Back. varela13, all rows `ReadOnlyText`, layout as Notification.
- Rows: `~/apps/emulators/*` with .so or .bin, except `chailove_libretro.so` and `nxengine_libretro.so` (79). Text from `<file>.alias` or file name. Unsorted. Empty: blank page. A does nothing.
- Y: page "Confirm to Delete?", text "Awaiting Input", footer B Cancel, A OK. A: "Applying..." 638 ms, then `rm` (no trash).

### ButtonsLayout (S/ButtonsLayout/__init__.py)
- Footer Nav., X UpdateRetroArch, B Back, A Toggle (117).
- `buttonslayout.png`, 300x150 frames, top-left (0,30): frame 0 "XBOX Compatible" (Y top, X left, B right, A bottom), frame 1 "SNES Compatible" (X top, Y left, A right, B bottom).
- A toggles at once, writes `xbox` or `snes` to `sys.py/.buttonslayout`; no restart.
- X: page "Overwrite RA conf", "Apply to RetroArch?". A copies `~/.config/retroarch/retroarch.cfg` to `.blbak`, then sets input_player1_a, b, x, y: xbox j,k,u,i; snes k,j,i,u. The four keys must already exist.
- Messages: "Completed! Your RA keymap: XBOX" (or SNES), "retroarch.cfg was not found.", "Cannot create .blbak", "retroarch.cfg cannot open.", "... cannot parse.", "... validation error.", "... cannot write.", "Internal error."

### Skins (S/Skins/__init__.py)
- Footer Nav, X Scan, B Back, A Select. notosanscjk15. "Default" first, then each folder in `/home/cpi/skins/`. Tick on the active one.
- A: "Applying...", writes the path to `~/.gameshell_skin` (Default deletes that file), 700 ms, restart. New folders appear only after X or a restart.

### GateWay (S/GateWay/__init__.py)
- Footer Nav, Y Clear All, B Back, A Select. Rows "USB Ethernet" (usb0), "Wi-Fi" (wlan0); tick on the interface holding the default route.
- A on the active row: box with the gateway address. On the other: "Applying...", `sudo ip route del 0/0`, then
  - usb0: takes the usb0 address; last octet 0 or 1 becomes +1, otherwise -1; `route add default gw` (209-220);
  - wlan0: if connected `sudo dhclient wlan0`, else "Wi-Fi is not connected".
- Y: "Cleaning up", deletes the default route, 800 ms, clears ticks. Not stored. Non-ARM: "Do it in GameShell".

### Lima (S/Lima/__init__.py)
- Footer Nav, B Back, A Select. notosanscjk12. "FBTURBO driver (Software Rendering)", "LIMA driver (Experimental GPU Rendering)". Tick: LIMA if `~/.lima` exists.
- A on the other row: "Applying...", renames `modesetting_drv.so` to or from `.lima`, edits `/etc/ld.so.conf.d/00-arm-linux-gnueabihf.conf`, ldconfig, 800 ms, **reboots without asking** (164-185).

### LauncherGo (S/LauncherGo/__init__.py)
- Confirm page "Confirm?", B Cancel, A Yes. A: "Rebooting to LauncherGo", 300 ms, `sed -i s/launcher/launchergo/g ~/.bashrc`, reboot.

### About (S/About/__init__.py)
- Footer Nav., B Back. Up/Down scroll 10 px, down to about 160 px.
- Rows, if known, in this order (245): "Processor:", "CPU cores:" (highest processor + 1), "CPU Mhz:" (cpu0 scaling_cur_freq / 1000), "Features:", "Memory:" (MemTotal kB / 1000 + " MB"), "Kernel:" (`uname -srmo`), "Launcher:" (stable 1.25), "OS Image:" (first 12 characters of `/etc/clockworkpi_os_image_version`).
- Label varela13 x=10, value varela12 just after it (label width + 16), wrapped at 135 px, at most 4 source lines and 12 words (U/multilabel.py:55-65). Rows start at y=10; at least 20 high, or text height + 10. No separators, no selector.
- Art from `about_bg.png`: crop (228,0,82,184) at (230,0); logo crop (65,232,191,68) centred 30 px below the last row's top.
- Everything is read once at start, CPU speed included.

### PowerOFF in Settings and 99_PowerOFF on the home page

| | Settings PowerOFF | 99_PowerOFF |
|---|---|---|
| Title / text | Power OFF / "Confirm Power OFF?" | Power OFF / "Awaiting Input" |
| Footer | B Cancel, A Yes | X Reboot, B Cancel, A Shutdown |
| A | picture, 3 s, `sudo halt -p` | same |
| X | nothing | `seeyou.png`, 3 s, `sudo reboot` |

Picture: `gameover.png` if battery < 20% or unreadable, else `seeyou.png` (S/PowerOFF/__init__.py:52-61).

## 3. Power options and timers
Page (S/PowerOptions/__init__.py): footer Nav, Y Detail, B Back, A Select. notosanscjk15. Tick + bold on the active row. Stored in `sys.py/.powerlevel`; empty = `balance_saving` (cfg:34).

| Row (in order) | Value | Dim | Screen off | Power off | Wi-Fi `iw power_save` |
|---|---|---|---|---|---|
| Power saving | supersaving | 10 | 30 | 120 | on |
| Balanced | powersaving | 40 | 120 | 300 | off |
| Server | server | 40 | 120 | 0 | off |
| Performance (default) | balance_saving | 40 | 0 | 0 | off |

(cfg:29-32, seconds, 0 = never; S/PowerOptions:346.)

- A: writes the file, sets Wi-Fi power saving, "Applying..." 1 s, resets the idle clock. Wi-Fi setting is applied again at start (cfg:71-79).
- Y: page "Power option detail" for the selected row: "Screen dimming", "Screen OFF", "Power OFF"; varela15, values varela12 at right. Formats: "10 seconds", "2 minutes " (trailing space), "5 minutes ", "Never" (119-143). B returns.

**Idle state machine** (`InspectionTeam`, run:190-270, checked about every 33 ms). **Each timer starts when the previous one fires:**

| Stage | When | Action |
|---|---|---|
| 0 | idle > dim | remember brightness, write 1; title bar refresh drops from every 3 s to about every 33 s |
| 1 | another "screen off" seconds | write 0, `_Closed` = True, drawing stops |
| 2 | another "power off" seconds | restore brightness, start 10 s countdown |

Totals without touching it: Power saving dims 10 s, off 40 s, countdown 160 s. Balanced 40, 160, 460 s. Server 40, 160, never. Performance 40 only.

- Wake: any launcher key press (run:413-416) or socket `keydown`. Brightness restored, timers reset, LED off. **The waking key is also acted on by the page**, except during the countdown, where it only cancels.
- Countdown (U/counter_screen.py): black, white text; "System shutdown in" varela15 centre (160,15); number varela120 centre; "Press any key to stop countdown" varela12 centre (160,225). 10 to 0, 1 s each, then `seeyou.png`, 3 s, `sudo halt -p`.
- LED `/proc/driver/led1` (run:87-139, 200 ms tick): only while the screen is off. First blink after 0.6 s, then 0.4 s on in every 2 s. Off at wake. It keeps blinking during the countdown.
- The launcher replaces itself with the game (`os.execlp`, run:356), so **none of this works while a game or app runs**. Music playback does not stop the timers either.

**Low battery**: run.py has no low battery handling. It lives in gsnotify (section 8), the < 20% picture above, and a < 5% check in `U/Emulator/rom_so_confirm_page.py:95`. Title bar battery steps: 0-6, 7-15, 16-20, 21-30, 31-50, 51-60, 61-80, 81-90, 91-100 (title_bar.py:142).

**Socket `/tmp/gameshell`** (run:520-585, one command per connection)

| Command | Effect |
|---|---|
| `esc` | sends Escape to the current page; does not wake the screen |
| `quit` | exits the launcher |
| `keydown` | counts as activity, wakes the screen |
| `poweroff` | up to 5 Escapes, then opens the 99_PowerOFF page; does not switch off by itself |
| `redraw titlebar` | updates download status, shows the canvas |

## 4. Wi-Fi (S/Wifi/*, through wicd over D-Bus)
**List**: footer Nav, Y Info, X Scan, B Back, A Enter. notosanscjk15.

| Part | Position |
|---|---|
| Tick if connected | x=14 |
| Name, first 20 characters | x=36 |
| Lock, if not "Unsecured" | left of the strength text |
| Strength, for example "88%" | right edge at x=295 |
| Signal icon | x=297, 18x18 |
| Selector | x=11, width 308 |
| Scroll bar | x=2, always drawn |

(net_item.py:116-192; wifi_list.py:224-236, 724-748.)
- Signal frames of `wifi.png`: 0 for strength 0, 1 for up to 25, 2 for 26-50, 3 for 51-75, 4 for 76-100, 5 airplane (title_bar.py:95-114).
- Order is wicd's network number. Opening the page does **not** scan. Empty list = blank page.
- Message box here is its own: veramono12, padding 10, black border (239-253).

| Key | Action |
|---|---|
| X | `Scan`; box "Wifi scanning..." until wicd reports the end; selection returns to the top |
| A, connected network | box with the IP address |
| A, other | keyboard "Enter wifi password", filled with the saved password in clear text |
| Y | info page |
| B | leaves; if connecting: cancel, "ShutDownConnecting...", leaves when wicd answers |

**Connecting** (577-596, 503-538): keyboard Y ("Done"). If already connected: "Launching...." while it disconnects (up to 10 tries, 100 ms), or "Disconnect first". Then it sets enctype `wpa-psk`, apsk, automatic=1, box "Connecting", `ConnectWireless`. Every 250 ms the box and the foot bar show "name: wicd status", untranslated.
**Info page** "Wifi info" (61-209): varela15 labels, varela12 values. "IP" ("Not Connected" if not), "MAC ADDR", "BSSID" (that order is inferred from 32-bit Python 2 dict order; code order is IP, BSSID, MAC ADDR). Footer Nav, X Disconnect (only when connected), B Back.
**Disconnect**: "Confirm Disconnect ?", A: "Disconnecting...", 400 ms.
wicd keeps the networks and passwords.

## 5. Bluetooth (S/Bluetooth/*, BlueZ, adapter hci0)
**List**: footer Nav, Y Info, X Scan, B Back, A TryConnect. notosanscjk15, name x=12 (max 34 characters), tick x=298 if connected. Hidden: devices with no name, a 1-character name, or a name that is only an address (569-575). Names of 2 or 3 characters show the address instead (net_item.py:310).
- Offline (airplane mode, or `hcitool dev` shows no hci0): A, X and Y do nothing and **nothing tells the user why** (624-635).
- X: box "Bluetooth scanning...", foot bar "Scanning..", StartDiscovery. No end time; runs until the page is left. Each device change rebuilds the list.
- A: nothing if connected; otherwise foot bar and box "Connecting", `Pair` (timeout argument 60000).
- B: always flashes "ShutDownConnecting...", because the check is hard-wired to True (510).

**Agent** (agent.py), capability KeyboardDisplay, path `/gameshell/bleagent`:

| Request | Behaviour |
|---|---|
| DisplayPasskey | box "Pair code: 123456", B returns |
| DisplayPinCode | meant "Pin code: ...", but line 156 uses `self.Pin` and fails |
| RequestPinCode, RequestPasskey, RequestConfirmation | meant to answer "0000", 0, yes; `set_trusted` is called without `self` (56, 62, 79), so they fail |
| AuthorizeService, RequestAuthorization | accepted silently |

Results, 1.5 s each: "Device paired" (then trusted and connected), "Timed out. Cancelling pairing", "Authentication Canceled", "Page Timeout", "Already Exists", "Authentication Failed", "Pair error". A keyboard page for typing a PIN exists but is never opened (745).

**Info page** "Bluetooth info": every BlueZ property of the device, name at left (varela15), value at right (varela12, UUIDs varela11), 20 characters, 0/1 shown as No/Yes. X disconnects ("Disconnecting...", "Disconnect failed", "DBus noreply"), Y forgets ("Forgeting...", "Forget failed", "DBus noreply"), 500 ms, back to the list. **Forget has no confirmation**: the "Confirm Forget?" page is created but never shown.

## 6. Keyboard (U/keyboard.py, keyboard_keys.layout)

| Section | Row 1 | Row 2 | Row 3 | Row 4 |
|---|---|---|---|---|
| 0 | 1 to 0 | q to p | a to l | [left] z x c v b n m [right] |
| 1 | 1 to 0 | Q to P | A to L | [left] Z X C V B N M [right] |
| 2 | ! @ # $ % ^ & * ( ) | - _ + = ~ ` [ ] { } | \| \ : ; " ' < > , . | [left] ? / [right] Space |

Together they cover all printable ASCII. [left]/[right] are `_L.png`/`_R.png` and move the text cursor.

| Button | Action |
|---|---|
| Arrows | move; Up/Down wrap in the column, Left/Right run on to the next or previous row |
| A or Start | type the key |
| B | backspace |
| X ("ABC") | next section, back and forth: 0, 1, 2, 1, 0 |
| LK1 (h) / LK5 (l) | next / previous section, no wrap |
| Y | Done |
| Menu | cancel, no callback |

- Footer "Nav.", Y Done, X ABC, B Backspace, A Enter.
- Keys veramono24, rows centred at y=84, 113, 142, 171, 15 px between keys; Space is bold veramono15. Selector fixed colour 126,206,244, radius 3, key size +6 by +1. Sections slide 320 px, about 31 frames.
- Text box (U/textarea.py) at (4,4), 312x60, `TitleBg`, radius 4, veramono24 colour 8,135,174, black "_" cursor, 2 lines shown, up to 64 characters. Never masked.

## 7. slider.py and info_page_list_item.py
`Slider` is only an empty base class (value and range); Sound and Brightness draw themselves. `InfoPageListItem`: 30 high, label x=10, value right minus 5, `ReadOnlyText` when `_ReadOnly`.

## 8. gsnotify
- `.xinitrc` starts `gsnotify-arm`, a Go program supplied **without source**. Facts from its machine code (solid for the numbers, inferred for names):
  - every 10 s reads the battery; if **below 2% and not charging** it runs `sudo halt -p` with no warning. No battery is ignored ("Battery not existed").
  - shows messages in its own window 320x24, text size 14, white on 255,0,77. Built-in defaults: 2000 ms display time and 30000 ms job interval (meaning inferred from the names DELAY_MS, DELAY_FREQ).
  - config `gsnotify.cfg`; listens on `/tmp/gsnotify.sock` for an enable/disable command. No launcher page uses it.
- It works during games, since it is a separate program.
- Job `00_lowpower.sh`: uses `upower`; under 5% "Low Battery: 5% of battery remaining", under 10% "Low Battery: 10% of battery remaining", printed as `{"type":"once","content":"..."}`. 10 to 19% prints nothing.

## 9. Bugs and surprises
**Power**
1. The countdown is probably never visible: FullScreen.SwapAndShow (U/full_screen.py:31-34) draws on `GlobalCanvas` but does not copy it to the display, so the old page shows at full brightness, then the device turns off (inferred). The credits screen has the same fault.
2. If the backlight file cannot be read, a key cannot stop the countdown (run:150).
3. An unknown word in `.powerlevel` raises KeyError in the main timer, which likely stops all input (inferred).
4. Socket `poweroff` searches for the label "PowerOFF", so it only works in English (run:573).

**Navigation**
5. Wifi info, Bluetooth info and ButtonsLayout have an `OnReturnBackCb` that goes back again, so leaving their confirm page, even with Cancel, goes back **two** levels.
6. Bluetooth pairing without a code ends by leaving the Bluetooth page for the Settings list (agent.py:187, 201), for success and for errors.

**Wi-Fi**
7. Always sets `wpa-psk`, so open and WEP networks probably cannot be joined.
8. The result (bad password, no DHCP) is only printed, never shown (460-477).
9. `daemon` is undefined at wifi_list.py:486: NameError on one path. A strength in dBm breaks `int()` in net_item.py:182.

**Bluetooth**
10. A on a device that is paired but not connected tries to pair again, gets "Already Exists" and **removes** the device. There is no plain reconnect.
11. Info footer: when connected, "Disconnect" replaces "Forget" on Y (256), but Y still forgets. Both X and Y then read "Disconnect".
12. Selection jumps to the top at every device update. The info selector drifts 2 px right at each redraw when there are 6 rows or fewer (87-91). A device with exactly one UUID shows "<empty>" (163).

**Other**
13. Volume key check compares "Sound volume" with "Sound Volume" (run:428, S/Sound/pages.py:12), so the overlay also appears on the Sound page and its pointer does not move.
14. Reloading a list (Cores, Notification, Skins) resets scrolling but not the selection, so the selected row can be off screen. Cores with an empty list sets selection to -1.
15. Keyboard: Left from the first key of row 2 goes to the last row, not row 1 (218). B at the start of the text deletes the character after the cursor (textarea.py:47-51).
16. GateWay deletes the default route before checking that the new one works. Two usb0 addresses (IPv4 and IPv6) can break the octet calculation.
17. The main loop clears the event queue on every pass (run:324), so fast key presses can be lost.

**Worth keeping**: timer totals, 9 volume segments, brightness 1 to 9, row and selector geometry, hint order X Y A B. **Worth fixing**: 1, 5, 6, 8, 10, 11, the missing confirmation for Forget and for the GPU switch, and the missing feedback in Time and in offline Bluetooth.

**Not determined**: what sends the socket commands (nothing in this tree does), and gsnotify's exact config and command format.

## 10. Home, icon pages and game lists

**Home** (U/main_screen.py, U/page.py)
- Title "GameShell". Icons 80x80 in one row, 20 px apart, first one centred at x=60, y=97.5 in the page area. Name below
  in varela15, 6 px under the icon. Footer: Nav, A Enter.
- The chosen icon stands 20 px higher, with the dashed ring `blueselector.png` (92x92) around it. A page with more than
  one icon starts on the second one. One icon: centred. Two: centred as a pair.
- Right and Left move the choice and slide the row by 100 px in 20 steps along a sine curve, except to or from the first
  and last icon, where only the ring moves. Past the end the choice wraps around.
- A opens, or shows "Launching...." for a second and starts. B or Menu goes back; on the home page nothing happens.
- Entries come from folders, sorted by name; `20_Retro Games` shows as "Retro Games" (the second part between "_").
  The launcher's own `Menu/GameShell` and the user's `/home/cpi/apps/Menu` are one list; a second `20_Retro Games` is
  merged into the first. Kinds, in this order: a page (`__init__.py`), an emulator (`action.config`), paid software
  (`compkginfo.json`), a program (`<name>/<name>.sh`), a folder of entries, and single `.sh` files.
- Icon: `<entry>/<name>.png`, else the skin's `Menu/GameShell/<name>.png`, else `blank.png` with the first two letters
  (varela40).

**`action.config`**: lines `KEY=value`. `ROM` folder, `ROM_SO` core, `EXT` endings with commas, `EXCLUDE` endings to hide,
`FILETYPE` file or dir, `LAUNCHER` command, `TITLE`, `SO_URL`. A `retroarch-local.cfg` beside it is passed with `-c`.

**Game list** (U/Emulator/rom_list_page.py)
- Rows 32 high, notosanscjk15, text at x=23, icon from `sys.png` at x=12 (0 folder, 1 file). Scroll bar at the right.
  Name: the file name with its ending, or the content of `<name>.alias`. Subfolders are read by the code but never listed.
- Footer: Nav, Y Del, X Scan, B Back, A Run, Select AddFav. Right opens "Favourite Games", Left or B goes back from there.
- Up and Down speed up: a step more for every press within 0.3 s, up to 5 rows. (Not taken over: the owner wants one row
  for one press, so only holding the button gets faster.)
- Select: group `cpifav`, box "Add to favourite list", 0.6 s. The game then leaves the normal list. In the favourites
  list, Y takes it out again.
- Y: "Confirm Delete ?", A moves the file into `.Trash` in the system's folder.
- Empty: `empty.png` with "Please upload data over Wi-Fi", varela22, `Disabled`.

**Title bar**, from the right: clock, battery, Wi-Fi, sound, Bluetooth, 18x18 each. Looked at every 3 seconds.
Sound icon: 0 to 10 %, to 30, to 70, above.
