# Stage 4a: what was found and measured

Owner's GameShell, December 2026. Kernel gs13.

## Sound through PipeWire

| What | Measured |
| --- | --- |
| Menu after the kernel starts (limit 12 s) | 10.3 to 11.9 s; 12.6 s before the user services waited for the launcher |
| Game C flat out, straight to the chip / through PipeWire | 87.3, 87.5 / 86.7, 86.5 pictures a second (1 % less) |
| Game A at normal speed | 60.2 pictures a second, no sound dropouts |
| Delay that PipeWire adds | about two steps of 16 ms; RetroArch asks for steps of 768 samples |
| Systems with sound through it | 15 of 15 |
| PipeWire stopped | games go straight to the chip, with sound |
| PipeWire killed during a game | the game plays on without sound; PipeWire is back within a second |
| PipeWire, WirePlumber and MPD at rest | below 1 % of one core (`pw-dump` 0.3 %) |

## What the device showed

| What | Why | Now |
| --- | --- | --- |
| The menu came later | PipeWire, WirePlumber and two Debian user services started together with the launcher | They wait for the launcher; the two are off |
| The PipeWire socket was off after installing | Switching off Debian's filter-chain takes the socket with it | First off, then on |
| The RTA page took 40 % of a core | Drawing the whole picture 15 times a second (25 ms each); the spectrum itself is 2.4 ms | 10 pictures a second |
| With TinyCloud off, port 445 was still open | Masking Debian's Samba does not stop the running one, and its links stayed | Stopped, switched off and masked |
| Avahi ran on a new card | Debian switches it on | It waits for TinyCloud |
| The launcher could not start for some minutes | A quick install without apt left a new dependency (MPD) out | Installed with apt |
| No picture after the TV was unplugged | The GameShell had started for the TV | Known since stage 1: a restart picks the screen |
