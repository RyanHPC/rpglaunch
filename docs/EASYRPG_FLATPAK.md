# EasyRPG Player on Linux

Use `./rpgrimoire doctor` to inspect availability. To install the Flatpak manually, use `flatpak install flathub org.easyrpg.player`. In [configuration](OPTIONS.md), set `easyrpg.backend` to `flatpak` and restart the desktop. Preserve the other keys.

- `auto` checks the native player first, then Flatpak. `system` and `flatpak` require the chosen backend. An explicit Wine selection is separate.
- The launcher passes filesystem permissions for that process, not a global Flatpak override. Saves need a writable game directory; prepared projects, cache and RTP resources need read access. Check the real targets of symlinks.
- Put accessible RTPs under `~/.local/share/rpgrimoire/rtp/2000` or `2003`. For MIDI, copy a readable SF2 into `~/.local/share/soundfonts` and set `soundfont`. Host paths under `/usr` may be inaccessible in the sandbox.
- Videos: the Flatpak Player cannot play them either. The launcher's cutscene bridge also watches the Flatpak process and freezes its process tree while mpv/ffplay on the host plays the file; see [cutscenes](CUTSCENES.md). The host player reads the game's `Movie` folder directly, so no Flatpak permission is needed for it.
- Leave `encoding` empty unless the project needs a specific code page. `932` is for CP932, not a universal fix. `cp932`, `windows-932`, surrounding spaces and full-width digits are accepted and passed to the Player as `932`; any other text is ignored. `warn_formats` controls the native player's warning after repeated format errors; it does not switch runners or restart a game.
