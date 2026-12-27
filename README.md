<p align="center"><img src="docs/images/rpgrimoire-banner-v5.svg" alt="RPGrimoire: a glitching purple eye above the RPGrimoire wordmark in black, white-edged worn typewriter letters with a mottled blue-violet glow, on a dark purple CRT screen" width="640"></p>

RPGrimoire is a Linux library and launcher for RPG Maker games (2000, 2003, XP, VX, VX Ace, MV and MZ). It scans your folders, detects each game's engine, picks an installed runner and keeps covers, favorites, play history and per-game settings. It includes no games and no runtime packages (RTPs).

## Install (Arch / Garuda)

```sh
./install.sh
./rpgrimoire doctor
```

Read [install.sh](install.sh) first. It installs the pacman packages and, with `paru` or `yay`, EasyRPG Player, EasyRPG RTP and NW.js from the AUR. `./rpgrimoire doctor --net` can download missing mkxp-z and NW.js runners.

## Use

`./rpgrimoire` opens the library. Add a folder with **Ctrl+O**, scan with **F5**, search with **Ctrl+F** and play with **Return**. The default library folder is `~/Games/RPG`. The interface is Qt Quick, with Qt Widgets and Tk as fallbacks; English is the default and Brazilian Portuguese is optional.

| RPG Maker | First choice when available |
| --- | --- |
| 2000, 2003 | EasyRPG Player (system, then Flatpak) |
| XP, VX, VX Ace | mkxp-z |
| MV | NW.js 0.29.4, then general NW.js |
| MZ | General NW.js |

Wine is the fallback. EasyRPG has no video decoder, so 2000/2003 cutscenes are played by mpv or ffplay ([details](docs/CUTSCENES.md)). In-game cheats and speed tools are experimental and off by default ([details](docs/CHEATS.md)).

> **Tested does not mean guaranteed.** The maintainer opened real games of all seven engines and they worked. Other titles may still fail because scripts, plugins and media formats vary. See [compatibility](docs/COMPATIBILITY.md).

## Terminal

`./rpgrimoire list` shows game names and ids; `scan`, `run`, `diagnose` and `audio-check` are also available (`--help` lists everything).

```sh
./rpgrimoire run --last               # play the most recently played game again
./rpgrimoire backup-saves "Game"      # copy its save files to the data folder
./rpgrimoire log "Game"               # show the log of its last launch
```

`backup-saves` only reads the originals; it skips saves kept in a Wine prefix or redirected with `mkxp.appdata`. Scanning never changes game files; launching an MV/MZ game may add lowercase symlinks to it.

## Documentation and tests

[Documentation index](docs/README.md) · [interface](docs/INTERFACE.md) · [configuration and data files](docs/OPTIONS.md) · [changelog](CHANGELOG.md)

```sh
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python3 -m unittest discover -s tests
```

When reporting a problem, include `./rpgrimoire --version`, the engine, the runner and the relevant lines of `./rpgrimoire log "Game"`, with private paths removed.

## License

[MIT](LICENSE). The bundled Jersey font has its own [Open Font License](src/rpgrimoire/ui/lumen/Jersey-OFL.txt).
The banner lettering is derived from Special Elite (Apache License 2.0).
