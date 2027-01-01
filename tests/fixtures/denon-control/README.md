# Setup interface answers of an AVC-X3800H and an AVR-X3600H

Real answers recorded by Varitras for Denon-Control
<https://github.com/Varitras/Denon-Control> (commit 649523c), copied here
unchanged from `crates/denon-protocol/tests/fixtures/http/` under its MIT
licence (`LICENSE`).

- `ajax_info_2_x3800h.xml`: `/ajax/info/get_config?type=2`, the channels of a
  5.1 signal and the speakers that play (the name of the Dirac Live slot was
  redacted by the author).
- `ajax_inputs_2_x3800h.xml`: `/ajax/inputs/get_config?type=2`, the input
  assignment, with HDMI, digital and analog sockets in use.
- `ajax_general_12_x3600h.xml`: `/ajax/general/get_config?type=12`, the
  information page while it shows the HDMI signal and the TV.
- `ajax_video_15_x3800h.xml`, `ajax_audio_15_x3800h.xml`,
  `ajax_speakers_21_x3800h.xml`, `ajax_inputs_7_x3800h.xml`,
  `ajax_general_24_x3800h.xml`, `ajax_network_14_x3800h.xml`: the print views,
  each a whole setup menu, in the receiver's menu language.
