# Project Status

Last updated: 2026-12-10
Current version: 0.1.6

## Goal

A Linux launcher for RPG Maker games that detects the engine, chooses a runner, prepares the runtime environment, and allows per-game overrides.

## Engine coverage

| Engine | Runner | Real game tested |
|---|---|---|
| RPG Maker 2000 | EasyRPG | Yes |
| RPG Maker 2003 | EasyRPG | No |
| RPG Maker XP | mkxp-z | No |
| RPG Maker VX | mkxp-z | No |
| RPG Maker VX Ace | mkxp-z or Wine | Yes |
| RPG Maker MV | NW.js 0.29.4 dedicated | Yes |
| RPG Maker MZ | System NW.js | Yes |

## Decisions already closed

- RM2000/2003 default to EasyRPG even when the game has videos, because Wine was unusable for the tested game on this system. Wine stays available as a manual override.
- RGSS engines default to mkxp-z. A game that looks worse under mkxp-z can be saved with a Wine preference.
- MV uses a dedicated NW.js 0.29.4 runtime with execstack, fontconfig, EGL, and per-game profile workarounds.
- MZ uses the system NW.js runtime.
- Window rules and compositor configuration are out of scope for now.

## Test suite

Current result: 80 unit tests, all passing.

The tests cover engine detection, runner policy, launch plan construction, CLI run behaviour, permanent runner overrides, list output, actionable doctor diagnostics, and the dedicated MV runtime.

## Delivered in v0.1.6

- Added `set-runner` and `clear-runner` for permanent per-game overrides.
- Added strict indexed-game resolution for commands that modify the library.
- Added saved override information to human and JSON list output.
- Added actionable installation and download instructions to `doctor`.
- Changed `doctor --net` to download only missing managed runners.
- Converted remaining repository code, comments, messages, GUI text, tests, and documentation to English.
- Expanded the validated suite from 60 to 80 passing tests.

## High priority

- Fix library merging so a game indexed through `rpgl run <folder>` outside `library_paths` survives later scans with its saved override.
- Test one real RPG Maker 2003 game.
- Test one real RPG Maker XP game.
- Test one real RPG Maker VX game.

## Medium priority

- Detect the MV version from rpg_core.js.
- Prepare optional support for older MV runtimes.
- Add per-engine and per-game compatibility profiles.
- Improve GUI layout and wording.
- Make smoke-test window capture more reliable.

## Low priority

- Revisit mkxp-z window scaling, only if more games are affected.
- Investigate real cutscene support for RM2000/2003.

## Never commit

Games, RTP data, Wine prefixes, downloaded runtimes, screenshots, logs, the local library index, the local configuration file, and caches.
