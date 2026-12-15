# Stage 4a: decisions made while building

Choices the plan did not settle, or that differ from it, each with what it costs if it was wrong. The decisions made
before building are in the [plan](../superpowers/plans/2026-12-15-stage-4a-sound-music-tinycloud.md).

## What the player notices

1. **Sound over HDMI moved to stage 4b.** ClockworkPi's kernel had no driver for the HDMI chip, so there is nothing to
   start from: it needs a path for sound between two chips in the kernel, tried several times on the owner's TV. *No sound
   on a TV until then.* The menu on a TV needed nothing: it is already drawn as large as fits, in the middle.
2. If the sound server crashes during a game, that game plays on without sound until it ends; the next game has sound
   again. *A silent rest of one game, after a rare crash.*
3. The RTA page draws 10 pictures a second, about a quarter of one processor core while it is open. 0.5 drew as fast as
   it could and used a whole core. *Bars a little less smooth.*
4. X "Scan" in the Music Library also looks for new music; on 0.5 new music came only with a restart. B on the Play List
   does not stop the music (the design: it plays on while browsing). *None.*
5. The TinyCloud key is 8 letters and digits without look-alikes, like `k7m2-p9xq`, not three words. *Slightly harder to
   say aloud.*
6. The volume icon in the title bar stays the same for every output; the Sound page says where sound goes. *A look at
   the Sound page.*

## Inside

7. PipeWire's and WirePlumber's settings go where both read them by themselves (`/usr/share/pipewire/...`). *None.*
8. `cpi`'s user services, and with them PipeWire, start after the launcher is up; Debian's filter-chain and mpris-proxy
   user services are off. With them all at once the menu came after 11.2 to 12.6 s. *Sound is ready a few seconds after
   the menu, not with it.*
9. The helper talks to PipeWire as root and follows it with one `pw-dump --monitor`. *None.*
10. Windows sharing runs as our own `gs-samba.service` with our own settings; Debian's Samba is off and masked. AirPlay is
    a user service of `cpi` into PipeWire. *None.*
11. Samba, shairport-sync and Avahi are dependencies, not recommendations: our apt settings install no recommendations.
    *About 60 MB on every card.*

## Small things left for later

- The menu now comes after 10.3 to 11.9 s (stage 3: 9.4 to 10.4), within the limit of 12.
- UAE+ (Amiga, without a Kickstart) once did not end within 10 s; ten more times it ended in under a second.
- Switching between screen and TV still needs a restart; unplugging the TV leaves the GameShell without a picture until then.
- The menu on a TV lags (owner, 2026-12-15): every picture is scaled 3x on the CPU. Stage 4b lets the display engine scale it, pixel look kept.
- From the final review, not fixed now:
  - An off of TinyCloud that is cut short (power gone) may leave AirPlay on until the next off.
  - Without Wi-Fi the TinyCloud page shows no key, also when TinyCloud is on (the cable address works).
  - The key is cpi's password, and cpi may use sudo: 8 characters (about 40 bits); 12 would cost nothing.
  - Choosing the Speaker by hand stays chosen: a headset that connects later does not take over.
  - Quick presses of the volume keys on a headset may land out of order.
  - A GameShell updated from 0.2 has no sound server until it starts again once.
  - gs-games sends sound to PipeWire's ALSA part but does not depend on it (gs-launcher does).
  - When TinyCloud cannot be put right at the helper's start, nothing shows it.

## Not tried

- Anything Bluetooth with a real headset, beyond pairing (stage 3): waits for the owner's session.
- Windows Explorer and AirPlay from another device: the owner's session.
- Any battery.
