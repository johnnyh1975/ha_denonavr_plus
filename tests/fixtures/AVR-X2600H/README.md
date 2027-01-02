# Setup interface answers of an AVR-X2600H

Real answers of the maintainer's AVR-X2600H, read on 2027-01-01 with an Apple TV
playing 4K 60 Hz HDR10. Nothing in them identifies the receiver (addresses are placeholders); the name its
owner gave to one input is replaced by "Media Player".

- `ajax_info_3.xml`: `/ajax/info/get_config?type=3`, the live video signal.
- `ajax_general_12.xml`: `/ajax/general/get_config?type=12`, the information
  page: signal, what the TV on each HDMI output reports, main zone and Zone 2.
- `ajax_general_12_no_signal.xml`: the same page a few minutes later, without a
  signal from the Apple TV.
- `ajax_general_12_tv_audio.xml`: the same page on TV Audio (ARC). The video
  signal has an output and no input. What the TV reports is the same in all three.
- `ajax_inputs_2.xml`: `/ajax/inputs/get_config?type=2`, the input assignment.
- `ajax_audio_10_off.xml`: `/ajax/audio/get_config?type=10` a few minutes after the one in
  `pages/`, now with the graphic equalizer off and without curves. Nobody had changed it; why it
  differs is not known.
- `ajax_network_2.xml`: `/ajax/network/get_config?type=2`, the network information.
  Address and both MACs are placeholders, and how the receiver writes a MAC is not
  recorded.
- `appcommand0300_signal_71_pcm.xml`, `appcommand0300_signal_stereo.xml`: `GetInputSignal` and
  `GetActiveSpeaker` over `/goform/AppCommand0300.xml`, read on 2027-01-02. First a film with 7.1 PCM on
  5.1 speakers (with `GetAudioInfo` and `GetVideoInfo` in the same request), then stereo with an
  upmixer and a silent subwoofer. The setup interface refuses the page of the channels on this receiver.

## All pages

`pages/` holds what the receiver answered when every page was asked for once, on
the same day with the same picture. `index.txt` lists them with their HTTP status; 000 is no
answer within 10 seconds. Inputs are named "Input 3" and so on where the owner had named them,
zones "Room 1" and "Room 2". The network information is left out.

- `type=1` of a section tells which menus the receiver has (1 no, 2 grayed out, 3
  yes). Pages of missing menus can answer all the same (`network` 10 to 13,
  `video` 13, `speakers` 10 and 12).
- `general` 12 was refused with HTTP 500 at first and answered a few minutes later; the later
  answer is here.
- `inputs` 7 and `general` 24 are print views. Their labels are empty, and `inputs` 7 is not
  valid XML: DVD's element has no name.
- `inputs` 2: TV Audio has input mode 2 here and had 6 in the file above.
