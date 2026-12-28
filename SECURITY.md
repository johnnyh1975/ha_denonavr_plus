# Security

## Reporting a vulnerability

Report it **privately**, not as an issue: [report a vulnerability](https://github.com/johnnyh1975/ha_denonavr_plus/security/advisories/new).

- Say which version you use, and how to reproduce it, if you can.
- You get an answer within 7 days.

## Supported versions

Fixes go into the newest version only. Update in the Marketplace or in HACS.

## What the integration talks to

**The receiver, on the local network only.** Home Assistant always opens the connection. Nothing listens for the receiver.

| Port | What for |
|---|---|
| 23, telnet | Control and state |
| 8080 or 80, HTTP | Its web interface |
| 10443 HTTPS, or 11080 HTTP | Its setup interface. The certificate is the receiver's own, so it is not verified. |
| 60006, HTTP | The device description, and the ACT service to choose a sound mode |
| 1255, HEOS | Music |

**Two things go further:**

- **Cover art:** HEOS names a picture on the music service's image server, and Home Assistant fetches it from there.
- **A chime of your own**, if you set an address for it: the receiver fetches it.

**Nothing else:** no account, no cloud service of its own, and no data sent anywhere.

**Diagnostics** leave out the receiver's address, MAC address, and serial number, and the address of a chime of your own.
