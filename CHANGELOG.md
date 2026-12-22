# Changelog

Notable changes are grouped by release using Keep a Changelog conventions. The source version is defined in [the package](rpglaunch/__init__.py).

## [Unreleased]

### Added

- Cutscenes for RPG Maker 2000/2003 under EasyRPG: EasyRPG has no movie decoder upstream, so a supervised launch now watches for the Play Movie command, freezes the Player, plays the file from `Movie/` fullscreen with mpv or ffplay (skip with Esc/Enter/q), resumes the game and refocuses it (Hyprland). Any failure falls back to the old behaviour. Original files are never modified.
- Capability detection of the installed Player (version, FFmpeg linkage, "not implemented" stub) in the launcher log, `./rpgl doctor` and the new `./rpgl video status|play|clear-cache`; `./rpgl movies` reports the bridge state.
- Optional managed native video Player slot (`runners/easyrpg-video`), with install-manifest integrity checks and a download that needs an https URL, a SHA-256 and explicit `video.managed.accepted`. Nothing is downloaded by default.
- `video` configuration section ([cutscenes guide](docs/CUTSCENES.md)).
- Qt Quick library with a selected-cover backdrop, skyline fallback, command search and task-based settings. Qt Widgets and Tk remain available as fallbacks.
- Background scanning, cancellation, favorites, aliases, cover controls, persistent exclusions and per-game properties.
- Configurable shortcuts, contrast and motion settings, thumbnail caching, a UI benchmark and offscreen checks.
- Optional in-game toolbar, speed, inventory and navigation controls for supported RGSS and NW.js projects.

### Changed

- Standardized English diagnostics, tool output, test expectations and guides. Kept optional Brazilian Portuguese and saved configuration values.
- Documented successful maintainer launches on all seven engines, runner selection, movie handling and limits of those tests.
- Consolidated the desktop and compatibility guides and organized UI tests by responsibility.

### Removed

- Unreferenced background artwork superseded by cover loading and the drawn skyline.

### Fixed

- Runner archive extraction no longer fails on Python versions without tar extraction filters (before 3.11.4); paths, links and device files that escape the target folder are rejected on every version.
- In-game cheat tool (RGSS and NW.js): non-UTF-8 hero or item names, cheat actions with no game loaded, and variables holding text no longer disable the tool or write NaN. The toolbar Reset icon now closes the toolbar, and windows that fail while being built are disposed instead of staying on screen.

## [0.1.8] - 2026-12-20

### Added

- Native mkxp-z selection for XP and VX alongside VX Ace. In-memory compatibility for selected Windows calls, legacy Ruby methods, Zeus fullscreen and recognized FMOD wrappers.
- Read-only diagnostics for loose script packs, Win32 calls, Ruby compatibility, audio formats and Vorbis loop metadata.
- Per-game profiles, EasyRPG Flatpak support, audio conversion cache and temporary session views.

### Fixed

- Recognized supported read-only FMOD loop-table access without accepting arbitrary file operations. Reported rejected sections and incomplete Win32 checks more clearly.

## [0.1.7] - 2026-12-19

### Fixed

- Applied the technical audit fixes recorded at `e82a8eb`.

## [0.1.6] - 2026-12-10

### Added

- Persistent runner overrides, override display in text and JSON lists, and downloads for missing managed runners.

### Changed

- Tightened indexed-game resolution and improved doctor diagnostics.

## [0.1.5] - 2026-12-10

### Added

- Initial tagged baseline for seven RPG Maker engines, runner policy and unit tests.
