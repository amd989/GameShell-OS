# Stage 4b part 2, the TV: what was found and measured

Owner's GameShell on the owner's monitor, 16 December 2026. Kernel gs14 (a trial), then gs15; gs-games 0.2.12, launcher
0.3.16. The owner wants to play on a bigger screen, games at 720p, the menu keeping its pixel look.

## The screen

- The monitor is an ASUS VG27A. Its EDID: HDMI mode, basic audio, one audio format; the panel is 2560x1440.
- The GameShell sends 1280x720 at most: the HDMI chip (IT66121) takes up to 165 MHz, 1440p needs about 240 MHz. The
  monitor doubles 720p to its panel with its own scaler and smooths it on the way. Nothing on the GameShell can stop that;
  what leaves the GameShell is sharp.
- U-Boot starts the TV's device tree when the cable is in at power on (`gs.video=hdmi`). Changing screens needs a restart.

## The menu

| Try | What was seen | Kept |
| --- | --- | --- |
| Launcher 0.3.12: the 320x240 picture enlarged 3 times on the processor, written into a 1280x720 buffer | Lagged | No |
| 0.3.15: the 320x240 picture on a plane of its own, enlarged 3 times by the display engine (the frontend), over a black 1280x720 picture | Smooth; 960x720 in the middle, the owner found it just "a 3x of the GameShell's menu" | As the way to show it |
| Kernel patch 0008: every phase of the frontend's scaler takes the source pixel only | No blending between pixels before the monitor's own | Yes |
| 0.3.16: the wide pixel menu, 426x240 on the plane, 3 times as big: 1278x720, one column of black each side | Home shows four icons, the bars and lists use the whole width; "Looks good" | Yes |

- The frontend accepts a source 426 wide (no fallback warning; `grab.py picture.png 41` reads 426x240 off plane 41).
- Pages with a drawn layout (About, Airplane, the music player, TinyCloud, Storage, Update, the knobs, the keyboard,
  Credits) stay 320 wide in the middle; their own paper fills the sides.
- The GameShell's own screen is unchanged: every 320x240 picture test passes as before.

## Games at 720p

| Game | On the monitor |
| --- | --- |
| RetroArch (NES, SNES, GBA tried) | 4:3 at 3 times, 960x720 in the middle |
| FreeDM, ChocoDM | 4:3 in the middle |
| OpenTyrian | 960x600 in the middle; the Christmas question shows |
| TIC-80 | The whole screen |
| Hurrican | Its intro in the middle |
| Cave Story | Was in a corner of a 640x480 picture (the monitor has no 320x240 mode); now starts at its own "1280x720" (427x240 drawn, 3 times, wide) when `gs.video=hdmi`, and 320x240 on the GameShell. A size chosen in its Options wins |
| PICO-8 (the owner's 0.2.4c) | Splore with the owner's favourites from 0.5, 4:3 in the middle; sound |
| NyanCat (ChaiLove in RetroArch) | 4:3 in the middle; sound |
| GBA, SNES, Game Gear from Retro Games | 4:3 in the middle; sound; a 0.5 save next to a game was brought over when it started |
| Planet-Busters (cage, X11), GSPLauncher (cage, cog), No.909 and Love2D games (LÖVE) | Drew their 320x240 in the top left corner of the TV (LÖVE in a 640x480 mode). Now, inside cage, `gs-fit` sets the TV to 640x480 at scale 2 (wlr-randr) first, and LÖVE goes into cage on a TV: they fill the screen. The owner's monitor stretches 640x480 to 16:9 (its own aspect setting may keep 4:3); cage cannot centre a 4:3 picture in 1280x720: at scale 3 it left the picture at the left with a strip beside it. Left as it is |
| GSPLauncher's MENU>EXIT | Its page ends with `nw.App.closeAllWindows()`, which only nwjs has: in cog a short MENU goes back a page but does not end it. Holding MENU (3 s) ends it, as any program. On the TV a white strip shows at the left and bottom of its page. Left as they are |
| GSPLauncher's list | Said EMPTY, on any screen: WebKit refuses a file page reading another file (menu.json). cog now starts with `--allow-file-access-from-file-urls=true`, as 0.5's nwjs allowed |

Every program above ended on MENU held and Home came back (`tv-round.sh`: press.py, grab.py, pw-top).

## Sound over HDMI: solved on 2026-12-22

The three pins to the HDMI chip (PB4 sync, PB5 bit clock, PB6 data) can be driven by the sound chip's second port (AIF2)
or by the processor's own I2S0. The first trial, below, used AIF2 and stayed silent; why was never found. I2S0 works, and
needs nothing from the speaker's card. Monitor: ASUS PA279, with speakers; the owner heard it ("Sounded clean").

- `sun8i-r16-clockworkpi-cpi3-hdmi.dts` has the I2S0 port, which mainline's A33 tree lacks, and a second card, `HDMI`
  (`simple-audio-card`). No other driver was needed. The Speaker Switch stays.
- 32 clocks for each sample, for 16 and 24 bits alike. PipeWire plays S24_LE at 48 kHz.
- The unmeasurable CTS count (ffffff) is there with working sound too, so it says nothing. The overflow flag comes once
  when playing starts; cleared, it stays away.
- Kernel patch 0009 (gs16) sends the audio infoframe. The monitor plays without it; a TV may need it.
- PipeWire 1.4.2 answers "ok" to a volume for an output where nothing has played yet, and forgets it: the first game
  would be at 100 percent. The helper plays half a second of silence there first.
- `wpctl set-default` (WirePlumber 0.5.8, armhf) says "Node not found" for every output, so choosing an output by hand
  cannot have worked in build 5, a Bluetooth headset included. The helper now writes `default.configured.audio.sink`
  with `pw-metadata`.

### The first trial (2026-12-16)

ClockworkPi's kernel had no driver for the HDMI chip's audio. The chip's audio input is wired to the codec's second
interface (AIF2: PB4 sync, PB5 bit clock, PB6 data).

The trial (kept in the workspace, not in the tree): a codec-to-codec link from AIF2 to the HDMI chip with
`audio-graph-card2`, 16-bit I2S at 48 kHz, and a small patch so the HDMI chip names its audio port.

- With the trial, every part of the path was powered while playing, with no error: AIF1, the AIF2 mixer, AIF2, the
  HDMI chip's I2S input.
- The codec was set right (AIF2 on, master, 16-bit I2S, 48 kHz), and so was the HDMI chip (HDMI mode, I2S 16 bit,
  N = 6144, channel status 48 kHz).
- The HDMI chip kept reporting an audio overflow (0x06 bit 7) and an unmeasurable CTS count (0x1A0..0x1A2 = ffffff). No
  sound came from the monitor's speakers or from headphones on its jack.
- Tried by hand without a change: an audio infoframe (mainline added one in May 2026), AIF2 at 64 fs, seven settings of
  0x58 (clock and oversampling), the chip's CRCLK.
- With the trial's card the "Speaker Switch" control is gone on the TV, so the trial is not shipped.
