# RPGLaunch

RPGLaunch is a Linux launcher for RPG Maker games. It detects the engine, chooses a runner, prepares the runtime environment, and lets the user override the runner per game when the automatic choice is not ideal.

Current status: active public development, version 0.1.6.

## Supported engines

| Engine | Default runner | Current status |
|---|---|---|
| RPG Maker 2000 | EasyRPG Player | Tested with a real game |
| RPG Maker 2003 | EasyRPG Player | No real game tested yet |
| RPG Maker XP | mkxp-z 2.4.0 | No real game tested yet |
| RPG Maker VX | mkxp-z 2.4.0 | No real game tested yet |
| RPG Maker VX Ace | mkxp-z 2.4.0 | Tested, one game prefers Wine |
| RPG Maker MV | Dedicated NW.js 0.29.4 | Tested with an MV 1.6.1 game |
| RPG Maker MZ | System NW.js | Tested with a real game |

## Runner policy

- RPG Maker 2000/2003: EasyRPG Player.
- RPG Maker XP/VX/VX Ace: mkxp-z.
- RPG Maker MV: dedicated NW.js 0.29.4 runtime.
- RPG Maker MZ: system NW.js.
- Wine: fallback, or per-game override.

Per-game overrides are stored in the local game library, so a compatibility exception stays local to the game that needs it.

## Requirements

- Linux with Python 3.11 or newer.
- PySide6 for the Qt interface. Tkinter is used as a fallback.
- EasyRPG Player for RPG Maker 2000/2003.
- mkxp-z for RPG Maker XP/VX/VX Ace.
- NW.js for RPG Maker MZ.
- Wine for fallback and per-game overrides.

## Installation on Arch/Garuda

Install dependencies:

    ./install.sh

Check the environment:

    ./rpgl doctor

Download missing dedicated runners:

    ./rpgl doctor --net

## Usage

Scan the configured game folders:

    ./rpgl scan

List detected games:

    ./rpgl list

Detect the engine of a single folder:

    ./rpgl detect /path/to/game

Run a game by id, name, or path:

    ./rpgl run /path/to/game

Show the launch plan without starting the game:

    ./rpgl run /path/to/game --dry-run

Force a runner for a single run. This does not change the saved preference:

    ./rpgl run /path/to/game --runner wine
    ./rpgl run /path/to/game --runner easyrpg
    ./rpgl run /path/to/game --runner mkxpz
    ./rpgl run /path/to/game --runner nwjs
    ./rpgl run /path/to/game --runner nwjs_mv

Save a permanent runner override for an indexed game:

    ./rpgl set-runner <game> wine

Clear the saved override and return to automatic runner selection:

    ./rpgl clear-runner <game>

The human-readable list marks saved choices, for example `override=wine`.
The JSON list preserves the `runner_override` field.

Open the graphical interface:

    ./rpgl gui

Run tests:

    python -m unittest discover -s tests

Current validated result: 80 tests, all passing.

## Documentation

- docs/COMPATIBILITY.md: measured behaviour per engine.
- docs/PROJECT_STATUS.md: current state and pending work.
- docs/ROADMAP.md: planned versions.

## Scope and limitations

This is a personal project under active development. Results are measured on a single machine: Arch-based Linux, Wayland with XWayland, NVIDIA, glibc 2.44. Behaviour on other setups is not guaranteed.

RPGLaunch does not include RPG Maker runtimes, RTP data, or games.

## License

MIT License. You can use, copy, modify, publish, distribute, sublicense, and sell the software. Keep the copyright and license notice as credit. The software is provided as is, without warranty or liability.
