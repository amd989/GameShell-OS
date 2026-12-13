GameShell test card: Linux 6.18 on the GameShell's own screen.

gs.txt        dclk = minimum LCD clock divider (1 = plain mainline, 6 = the
              community's flicker fix). Also in the on-screen menu.
gs-log.txt    written about a minute after each boot: send this one back.
reached-*     how far the boot got, if the screen stays dark.

Optional, for remote debugging. Make these two files on this partition:
wifi.txt      ssid=My network
              psk=my password
              country=US
ssh-key.txt   your SSH *public* key. Then: ssh gs@<address shown on screen>
Without ssh-key.txt SSH stays off. There is no password login.
