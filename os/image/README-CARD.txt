GameShell OS: the part of the card a PC can always read.

Wi-Fi and SSH, if you want them. Make these two files here, then start the GameShell:
wifi.txt      ssid=My network
              psk=my password
              country=US
ssh-key.txt   your SSH *public* key. Then: ssh cpi@<address shown on the screen>
Without ssh-key.txt SSH stays off. There are no passwords to log in with.
Anyone holding this card can read wifi.txt.

Fewer cuts in Bluetooth sound: copy /lib/firmware/brcm/bcm43438a1.hcd from ClockworkOS 0.5 to this place and keep it
here (older GameShells: bcm43438a0.hcd). It belongs to the chip's maker, so we cannot include it.

Games, music and saves are on the card's third part, "GAMES". The GameShell makes it the first time it starts.
Windows may offer to FORMAT a part of this card. Always say no: that part is the system itself.

gs.txt        settings for starting up: kernel = new or prev (the one before), dclk = LCD clock divider
gs-log.txt    written about a minute after each start
kernel        the newest kernel and the one before it
