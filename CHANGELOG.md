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
- Runner downloads (`doctor --net`, managed video Player): a connection that closed early was reported as a finished download and the truncated file was cached; it is now checked against Content-Length, written to a private temporary file and moved into place atomically (a previous good archive is kept on failure). A truncated or corrupt `.tar.gz`/`.tar.xz` no longer crashes with `EOFError` and is discarded and downloaded again; `http.client` errors are handled.
- The managed video Player folder (`runners/easyrpg-video`) and half-installed `.stage-*` folders are no longer found by the generic runner lookup, which had turned the managed build into the regular EasyRPG for every game and bypassed its integrity check.
- An empty or truncated `nwjs-mv/fonts.conf` (interrupted write, or a second MV game starting while it was written) is rewritten atomically; it used to be kept forever and made the MV runtime abort.
- Wine: an empty `wine.prefix` no longer resolves to the current directory; the default prefix is used.
- EasyRPG `encoding` accepts full-width digits (Japanese IME), spaces and `cp932`/`windows-932`; the Flatpak command line gets the same normalised value.
- `.rpglengine` saved with a UTF-8 BOM is honoured.
- Cutscene bridge: movie files whose on-disk names are raw Shift-JIS bytes are found even when a character ends in 0x5C (the name used to be cut there like a folder separator).
- Running two games at once: `rpgl run` now merges only its own launch record into the freshly read index under a lock, so a game that finishes later no longer erases the play count, last-played time or edits of another game.
- A game's output is still drained when the log cannot be written (disk full) or the output monitor fails; the pipe used to be closed and the game died of SIGPIPE.
- The temporary NW.js package made for the speed tool (`rpgl-speed-*` in the cache) is removed when the game exits instead of accumulating.
- mkxp-z: a game folder that is not valid UTF-8 is no longer written to `mkxp.json` as a lone-surrogate escape (mkxp-z then uses its working directory, which is set from the raw bytes); other non-UTF-8 settings fail with a clear message. An mkxp-z installed in a folder RPGLaunch cannot write to (for example `/usr/bin`) now falls back to the next runner with a log message instead of failing with "Permission denied".
- A `config.json` rejected by validation is copied to `config.rejected-<hash>.json` before the defaults that replace it can be saved over it (for example by adding a library folder).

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
