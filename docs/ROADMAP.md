# Roadmap

## v0.1.5: base

Status: done.

- Runner policy for all seven supported engines.
- 60 unit tests passing.
- EasyRPG path validated with a real RM2000 game.
- Per-game Wine override validated with a real VX Ace game.
- Dedicated NW.js 0.29.4 path validated with a real MV 1.6.1 game.
- System NW.js path validated with a real MZ game.
- Private repository created.

## v0.1.6: CLI and diagnostics

Goal: make the launcher easier to operate from the terminal.

- Add a CLI command to set a permanent runner override.
- Add a CLI command to clear a permanent runner override.
- Show saved overrides in list.
- Explain missing runners in doctor, including what to install.
- Reduce noisy output during tests.

## v0.1.7: engine coverage

Goal: validate the engines that still have no real game tested.

- Add a real RPG Maker 2003 game to smoke testing.
- Add a real RPG Maker XP game to smoke testing.
- Add a real RPG Maker VX game to smoke testing.
- Record the measured result for each engine.

## v0.1.8: compatibility profiles

Goal: handle problem games without breaking games that already work.

- Per-engine compatibility profiles.
- Per-game compatibility profiles.
- MV version detection.
- Optional support for older MV runtimes.
- Detect RGSS scripts that use Win32API.
- Clearer warnings for native plugins.

## v0.2.0: first public candidate

Goal: make the project usable on a machine other than the development one.

- Complete installation guide.
- Reliable doctor --net.
- Usable GUI for the full workflow.
- Updated compatibility table.
- Release notes.
