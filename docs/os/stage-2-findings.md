# Stage 2: what was found and measured

## On the PC, before the device

The emulators are ARM programs. They were first run on the PC in an ARM processor simulator, without screen and sound,
with the free test games and the owner's five games. That showed faults which would have looked like a dead game on the
device:

| Emulator | What was wrong | Now |
| --- | --- | --- |
| Gearsystem 3.9.27 | Refused a game with a few bytes too many at its end. 0.5's old version played it | Plays it (patch, test) |
| PocketSNES | Endless loop at the first picture: two functions never returned a value, which today's compilers punish | Runs (patch, test) |
| PocketSNES | Did not notice that the system switches off | Writes the save and ends (patch, test) |
| gpSP standalone | Crashed at once: it jumps into code it has just written, which Linux since 5.8 forbids unless asked | Asks (patch, test) |
| gpSP standalone | Waited for a key before every game because of the free BIOS | No warning (patch, test) |
| snes9x2005_plus | Its build rules did not recognise the GameShell's processor: built without its fast instructions | Recognised (patch, test) |
| mupen64plus 2.6.0 | Does not compile for ARM | One line added (patch) |
| uae4arm | Has a free replacement for the Amiga's ROM (AROS) built in | Used when there is no Kickstart file |

## On the device

Filled in as the tests run.
