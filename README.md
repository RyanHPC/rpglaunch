<p align="center"><img src="docs/images/rpgrimoire-banner-v4.svg" alt="RPGrimoire: a glitching purple eye above the RPGrimoire wordmark in black, white-edged worn typewriter letters with a mottled blue-violet glow, on a dark purple CRT screen" width="640"></p>

<p align="center">Keep your RPG Maker games in one library and launch them on Linux.</p>

# RPGrimoire

RPGrimoire is a Linux library and launcher for RPG Maker games. It identifies projects, selects an available runner and records the result of supervised launches. It does not include games or their runtime packages (RTPs).

## Library

The PySide6 desktop uses Qt Quick (QML). Its scanlines, pixel lettering and city skyline take inspiration from *Serial Experiments Lain*. A blurred copy of the selected game's cover colours the background while the whole cover is shown sharp beside a grid or dense list; drawn signal cards and a skyline replace missing art. Qt Widgets handles a failed Quick startup. If the Qt interface cannot be imported, the launcher tries Tkinter.

Search, filter by engine, mark favorites, change covers and keep per-game settings. See the [interface guide](docs/INTERFACE.md) for keyboard controls and removal behavior.

## Supported engines

| RPG Maker | First choice when available |
| --- | --- |
| 2000, 2003 | EasyRPG Player (system first, then Flatpak in automatic mode) |
| XP, VX, VX Ace | mkxp-z (managed download tries 2.4.0 first) |
| MV | Dedicated NW.js 0.29.4, then general NW.js |
| MZ | General NW.js (managed download defaults to 0.120.0) |

Wine can be selected or used when native runners are missing. A crash does not trigger a second launch. See [compatibility and exceptions](docs/COMPATIBILITY.md).

> **Tested does not mean guaranteed.** The maintainer opened real games through RPGrimoire on their machine for **all seven engines**. The games worked in those tests. Individual titles may still fail to start or behave incorrectly because scripts, plugins and media formats vary. This is not a full playthrough or a test of every runner.

## Install on Garuda / Arch Linux

From a checkout of this repository, review [install.sh](install.sh), then run:

```sh
./install.sh
./rpgrimoire doctor
```

The installer uses pacman for Python 3, PySide6, Tk, Wine and media tools. With paru or yay it also requests EasyRPG Player, EasyRPG RTP and NW.js. Otherwise it prints the package names. Supply any other required RTPs yourself. Optional: `./rpgrimoire doctor --net` attempts to download missing managed mkxp-z and NW.js runners. Review download sources before using them.

## Quick start

`./rpgrimoire` opens the desktop. Add a folder with **Ctrl+O**, scan with **F5** and search with **Ctrl+F**. Select a game and press **Return** to play. The default library root is `~/Games/RPG`.

For a terminal-only inspection, replace the example path with a project folder:

```sh
./rpgrimoire scan
./rpgrimoire list
./rpgrimoire detect /path/to/game
./rpgrimoire run /path/to/game --dry-run
```

## Handy commands

Run `./rpgrimoire list` for game names and ids.

```sh
./rpgrimoire run --last               # play the most recently played game again
./rpgrimoire backup-saves "Game"      # copy its save files to the data folder
./rpgrimoire log "Game"               # show the log of its last launch
```

`backup-saves` copies the standard saves (RPG Maker 2000 to MZ) to `~/.local/share/rpgrimoire/save-backup-<id>-<date>-*/saves/` and only reads the originals. To restore one, copy it back by hand into the same subfolder of the game. It refuses linked saves, and it does not include saves redirected with `mkxp.appdata`, saves in a Wine prefix or custom save formats. `log` prints up to 200 lines (`--lines 0` for all); games running at the same time can mix their output.

A game folder may be a symbolic link (for example to another disk). Links that point back to a folder above themselves or above the library are ignored.

## Settings

Open Settings with **Ctrl+,** or Properties with **Alt+Return**. English is the default; Brazilian Portuguese remains optional. [Configuration](docs/OPTIONS.md) covers XDG paths, runner preferences and profiles. Scans update the index, not game files. During play, NW.js case correction can create lowercase symlinks in the project. Wine keeps original movies. For RM2000/2003 cutscenes EasyRPG has no decoder, so the launcher plays them with mpv or ffplay at the right moment ([cutscenes](docs/CUTSCENES.md)).

## In-game tools

Experimental tools are **off by default**. Back up saves first. With tools enabled on supported mkxp-z and NW.js projects, **F6** toggles the toolbar, **F10** normally opens the cheat menu, **F7** cycles speed and **F8** holds turbo. EasyRPG uses its own controls. Read the [controls and limitations](docs/CHEATS.md).

## Troubleshooting

**"Couldn't play movie" after a cutscene (RPG Maker 2000/2003).** This yellow line can stay on screen for a few seconds after a video. It is printed by EasyRPG Player itself, which has no video decoder; RPGrimoire has already played the video with mpv or ffplay. It is not an error. If you did *not* see the video, run `./rpgrimoire video status` and `./rpgrimoire log "Game"`.

Run `./rpgrimoire diagnose /path/to/game` for a project report or `./rpgrimoire audio-check /path/to/game` for loose audio. Neither launches the game. Packed scripts limit offline inspection.

**Report a problem** in this repository's Issues with `./rpgrimoire --version`, the engine, relevant lines from `~/.local/state/rpgrimoire/rpgrimoire.log` and, if possible, the game name. Include the runner and steps to reproduce. Redact private paths.

## Development and tests

Run from the repository root. Qt tests need PySide6; Ruby, Node.js, FFmpeg and Python mutagen enable additional checks. Review any skips.

```sh
python3 -m unittest discover -s tests
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python3 -m unittest discover -s tests
```

See the [documentation index](docs/README.md) and [changelog](CHANGELOG.md).

## License

[MIT](LICENSE). The bundled Jersey font has its own [Open Font License](src/rpgrimoire/ui/lumen/Jersey-OFL.txt).
