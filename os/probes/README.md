# Probes

Experiments and measurements, run by hand on a GameShell over SSH. Nothing here goes into the image.
Copy one over and run it as root, for example:

    scp os/probes/heat.py cpi@<address>: && ssh cpi@<address> sudo python3 heat.py

`heat.py` comes first: it must print `PASS` before any emulator runs on the device.
