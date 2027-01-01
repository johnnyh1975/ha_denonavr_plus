# Setup interface answers of an AVC-A10H

Real answers recorded by Henrik Widlund for rusty-denon-marantz
<https://github.com/henrikwidlund/rusty-denon-marantz> (commit d82ef26),
copied here unchanged from `crates/denon-marantz-proto/tests/data/xml/` under
its MIT licence (`LICENSE`). The input names are kinds of devices.

- `AVC-A10H-web-video-signal-hdr10.xml`, `AVC-A10H-web-video-no-signal.xml`:
  `/ajax/info/get_config?type=3`, the live video signal with a 4K 50 Hz HDR10
  source, and without a signal.
- `AVC-A10H-web-audio-channels.xml`, `AVC-A10H-web-audio-channels-atmos.xml`:
  `/ajax/info/get_config?type=2`, the channels of a stereo signal, and Dolby
  Atmos, which has a name in place of the channel list.
- `AVC-A10H-web-inputs-assign.xml`: `/ajax/inputs/get_config?type=2`, the input
  assignment.
- `AVC-A10H-web-inputs-source-levels.xml`: `/ajax/inputs/get_config?type=5`, a
  level each for the analog and digital sockets of the input played.
