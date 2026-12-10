# Project Status

Last updated: 2026-12-10
Current version: 0.1.5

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

Current result: 60 unit tests, all passing.

The tests cover engine detection, runner policy, launch plan construction, CLI run behaviour, and the dedicated MV runtime.

## High priority

- Test one real RPG Maker 2003 game.
- Test one real RPG Maker XP game.
- Test one real RPG Maker VX game.
- Add CLI commands to set and clear a permanent runner override.
- Improve doctor output so missing runners explain what to install.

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
