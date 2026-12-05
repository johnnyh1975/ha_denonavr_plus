# Security

## Reporting a vulnerability

Please report a vulnerability **privately**, not as an issue:
[report it here](https://github.com/johnnyh1975/ha_denonavr_plus/security/advisories/new).
You get an answer within 7 days. Say which version you use and, if you can,
how to reproduce it.

## Supported versions

Fixes go into the newest version only. Update through HACS.

## What the integration talks to

- **The receiver, on the local network only:** telnet (port 23), its web
  interface (80 or 8080), its setup interface (HTTPS 10443, with the
  receiver's own self-signed certificate, so it is not verified), its UPnP
  interface (60006: the device description, and the ACT service to choose a
  sound mode) and HEOS (1255). Home Assistant always opens the connection; nothing listens for
  the receiver.
- **Cover art:** HEOS names the picture of what plays as an address on the
  music service's image server, and Home Assistant fetches it from there to
  show it.
- **A chime of your own**, if you set an address for it: the receiver
  fetches it.

There is no account, no cloud service of its own, and no data sent
anywhere else. Diagnostics leave out the receiver's address, MAC address,
serial number and the address of a chime of your own.
