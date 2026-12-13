# How fast 0.5 is

Measured on the owner's old card, so that "not slower than 0.5" means something.

The owner:

1. Put the 0.5 card in. Time it with a phone, from pressing power until the menu can be used. Three times.
2. For each system there is a game for: start it, open RetroArch's menu with Shift+MENU, then Settings > On-Screen
   Display > On-Screen Notifications > Display Framerate. Play for a minute and note the number and the game.
3. To let the PC read the rest, run this once in PowerShell. It asks for the 0.5 card's password:

       type $env:USERPROFILE\.ssh\id_rsa.pub | ssh -o UserKnownHostsFile=~/.ssh/known_hosts_gameshell05 -o HostKeyAlias=gameshell05 -o StrictHostKeyChecking=accept-new cpi@<address> "mkdir -p .ssh && cat >> .ssh/authorized_keys && chmod 700 .ssh && chmod 600 .ssh/authorized_keys"

   The old card has another host key than the new one at the same address, so it gets a list of its own here.

Then, reading only:

    free -m; systemd-analyze; cat /sys/devices/system/cpu/cpufreq/policy0/scaling_{governor,max_freq}
    cat ~/.config/retroarch/retroarch.cfg; ls -R ~/apps/Menu | head -200

Results go into `docs/os/stage-1-findings.md`.
