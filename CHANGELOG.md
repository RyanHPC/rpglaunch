# Changelog

Notable changes are grouped by release using Keep a Changelog conventions. The source version is defined in [the package](src/rpgrimoire/__init__.py).

## [Unreleased]

### Renamed

- **The project is now called RPGrimoire.** The command is `./rpgrimoire`, the package lives in `src/rpgrimoire`, and the environment variable for tracebacks is `RPGRIMOIRE_DEBUG`. Your folders are moved on the first start without copying or deleting anything ([details](docs/OPTIONS.md#folders-from-the-old-name)).

### Changed

- Menus and option screens were reorganised. The game menu starts on Play and groups the cover actions; Commands keeps the everyday entries and moves the rest under Advanced; Details is part of Properties (Ctrl+3 opens it). Settings and Properties have Basic and Advanced pages, a sentence per option, Automatic with the value in effect, lists and file pickers instead of typed codes, and ask before discarding changes. See [the interface guide](docs/INTERFACE.md).
- Fixed: on a first run, adding a folder also changed the built-in defaults until restart.
- The eye is the symbol everywhere: in the top left corner (your own `symbol.png` still wins), as the window icon, in the new `assets/rpgrimoire.desktop` entry and, above an animated RPGrimoire wordmark, at the top of the README.
- The Qt Quick grid shows each game's title under its cover, on one line, and fits whole rows to the window (six games at 1288×680).
- The corner text became an original symbol with a continuous glitch (still when unfocused, while a game runs or with Reduce motion).
- `≡` lists only application commands; game actions are in `•••`. The `Commands` entry that reopened the menu is gone (Ctrl+K unchanged).
- Clearer favorite and `•••` buttons; the large cover lines up with the grid.

### Added

- A `symbol.png` in the configuration folder replaces the eye, with its own colours (see the [interface guide](docs/INTERFACE.md#your-own-symbol)).
- Library grid showing whole covers, a dense one-line-per-game list, shelf tabs, an always visible search field and engine/sort/view controls in the Qt Quick desktop.
- Drawn "signal" cards (poles, wires and initials) for games without a title image.
- Keyboard navigation for the whole Qt Quick interface: arrows, Home/End and Page Up/Down in the library, Tab and Return/Space on buttons, arrows in menus, and the Settings, Properties, removal and restore dialogs.
- `./rpgrimoire backup-saves <game>` copies the standard save files to the data folder; `./rpgrimoire log <game>` shows the log of the last launch of one game; `./rpgrimoire run --last` starts the most recently played game.
- Cutscenes for RPG Maker 2000/2003 under EasyRPG: EasyRPG has no movie decoder upstream, so a supervised launch now watches for the Play Movie command, freezes the Player, plays the file from `Movie/` fullscreen with mpv or ffplay (skip with Esc/Enter/q), resumes the game and refocuses it (Hyprland). Any failure falls back to the old behaviour. Original files are never modified.
- Capability detection of the installed Player (version, FFmpeg linkage, "not implemented" stub) in the launcher log, `./rpgrimoire doctor` and the new `./rpgrimoire video status|play|clear-cache`; `./rpgrimoire movies` reports the bridge state.
- Optional managed native video Player slot (`runners/easyrpg-video`), with install-manifest integrity checks and a download that needs an https URL, a SHA-256 and explicit `video.managed.accepted`. Nothing is downloaded by default.
- `video` configuration section ([cutscenes guide](docs/CUTSCENES.md)).
- Qt Quick library with a selected-cover backdrop, skyline fallback, command search and task-based settings. Qt Widgets and Tk remain available as fallbacks.
- Background scanning, cancellation, favorites, aliases, cover controls, persistent exclusions and per-game properties.
- Configurable shortcuts, contrast and motion settings, thumbnail caching, a UI benchmark and offscreen checks.
- Optional in-game toolbar, speed, inventory and navigation controls for supported RGSS and NW.js projects.

### Changed

- Quieter Qt Quick library. Fewer, larger covers with no captions, shown in whole rows; the selected game is a large cover, its title and three buttons. Tabs, engine, sort and grid/list controls are one view button; Settings is in the `≡` menu; search opens from a magnifier or Ctrl+F; the footer (game count, paging arrows, key legend) and the clock were removed from the main screen. Every action stays available by mouse and keyboard, and F1 now lists the navigation keys.
- Engine, path, play count, last play and cover size moved to Details.
- Drawn cards in the grid carry the game's name instead of an engine tag.
- Menus show shortcuts in their own column and return keyboard focus to the button that opened them.
- The selected cover is no longer cropped to fill the window. A blurred, darkened copy colours the background and the whole cover is shown sharp beside the game details (pixel art stays crisp).
- The `grid` view is now a real grid (it used to be a list with thumbnails); `cover_w` and `cover_h` set the card size and shape.
- The top-bar menu and the bottom Commands button are merged into one Commands button that opens the searchable palette, which now includes engine filter and sort order.
- In the grid, hovering selects a cover only after the pointer rests, so moving to Play does not change the game.
- Standardized English diagnostics, tool output, test expectations and guides. Kept optional Brazilian Portuguese and saved configuration values.
- Documented successful maintainer launches on all seven engines, runner selection, movie handling and limits of those tests.
- Consolidated the desktop and compatibility guides and organized UI tests by responsibility.

### Removed

- Unreferenced background artwork superseded by cover loading and the drawn skyline.

### Security

- **casefix** (run at every MV/MZ launch): a game shipping `.rpgrimoire` or `.rpgrimoire/links.rpgrimoire-case` as a link made RPGrimoire append lines built from the game's file names (`img/x$(command)`) to any file the user can write, such as `~/.bashrc`. A linked or non-regular registry is now refused, and names with line breaks are not linked.
- A small XYZ title image could expand to gigabytes during `rpgrimoire scan`; decompression is limited to the size in its header.

### Fixed

- The test suite used the real user folders; it now runs with a throwaway `HOME`, and selects the offscreen platform when there is no display.
- A game shipped inside a folder called `data` is named after the folder above it (updated on the next scan).
- `doctor` suggested installing `easyrpg-player` with pacman; it is an AUR package.
- `install.sh` did not request `qt6-svg`.
- `tools/smoke_games.py` ignored `XDG_STATE_HOME`, stopped the test suite after 60 seconds and always reported a missing video backup.
- The command menu footer now shows only the time and the number of games.
- "1 plays" now reads "1 play".
- RGSS games with converted or forced audio crashed with `SystemStackError` when a script aliased `Audio.bgm_play` (or `bgs`/`me`/`se`): the audio map now replaces the methods instead of prepending a module.
- Speed tool, mkxp-z: the volume menu called `Audio.master_volume`, which mkxp-z does not have. It now changes music and effects (see [controls](docs/CHEATS.md#volume)).
- Speed tool, NW.js: the volume menu assumed 100%, so "Volume -" could make a quieter game much louder. It now steps from the player's own options.
- Speed tool: `speed_indicator` values `toolbar`, `toast` and `both` behaved the same.
- One invalid value in `config.json` discarded the whole file; only that value now falls back.
- Two programs saving `config.json` erased each other's changes.
- A symlinked `config.json` or `library.json` was replaced by a plain file; an unreadable one was overwritten.
- The documented `audio.trackers` setting was reported as unknown.
- Library entries lost fields written by a newer version; a rescan also forgot the last runner used.
- `rpgrimoire scan` silently ignored game folders that are symbolic links.
- One folder with a deeply nested `package.json`, an unsupported zip header or no search permission aborted the whole scan.
- `rpgrimoire scan` did not recreate a cover deleted from the cache.
- `install.sh` did not print the mkxp-z instructions when no AUR helper was found.

- Library window (Qt and Tk) saved the whole list it kept in memory and erased the plays, last-played time and runner that `rpgrimoire run` (or `set-runner`) recorded while it was open. It now saves through `library.persist()`, a per-field merge under the index lock: what the window changed wins, everything else is taken from the file; games added meanwhile are kept and games removed in the window stay removed. The screens are unchanged.
- A launcher killed (SIGKILL, crash, a GUI thread without a signal handler) while a cutscene played left the game frozen in SIGSTOP for good. A small guard process in its own session now watches a pipe held by the launcher and sends SIGCONT to the frozen processes (only if they are still the same stopped processes) when the launcher disappears; a normal resume releases it without signalling.
- The mpv key file used by the cutscene bridge was truncated in place, so a player started halfway through a rewrite (or after a crash) could read an empty file and have no key to skip with; it is replaced atomically, an undecodable file no longer raises `UnicodeDecodeError`, and an unwritable cache is reported as such.
- A runner requested by the user (profile, `set-runner`, `--runner`, `preferred`) that is not installed, disabled or misspelled silently fell back to the automatic choice. `runners.choose` now says why in its reason (launch log, `diagnose`), and `rpgrimoire run` prints a warning before launching.
- With two NW.js releases installed, `nwjs_version` (and the new `nwjs_mv_version` default) had no effect: the first folder in alphabetical order won, and a new download could return the old binary. The configured release now wins, `doctor` warns when the installed release differs and `doctor --net` downloads the configured one; a version that is not a release number (for example `../x`) is rejected.
- mkxp-z with a Shift-JIS game folder: omitting `gameFolder` does not make mkxp-z use the launcher's working directory. Unless built with `-DWORKDIR_CURRENT`, its `main()` changes into the directory of its own executable and `Config::read()` only changes into the game when `gameFolder` is set, so the wrong folder was loaded. `mkxp.json` now points to an ASCII symbolic link (`<cache>/mkxp-games/<id>`) that resolves to the real folder; nothing is written into the game folder.
- Configuration errors named only the setting (`theme`) inside a Python `UserWarning`. Messages now give the full key (`video.volume`), the value, the rule, whether the file was used and where the copy of a rejected file was kept; unknown or misspelled settings are reported with a suggestion; a read-only configuration folder no longer aborts every command; a failed save names the file and leaves the previous one intact.
- A damaged `library.json` (or `ignored.json`) was overwritten by the next scan or save and its readable parts were lost; a copy (`library.damaged-<hash>.json`) is kept first, and the warnings say what was skipped.
- `rpgrimoire casefix` on a missing folder printed a traceback; `rpgrimoire movies` on one reported success. Both now say the path is not a folder and exit 2. `rpgrimoire list` marks games whose folder is gone, and `run`, `diagnose` and `audio-check` explain a moved, deleted, unmounted or unreadable game folder. `rpgrimoire scan` names library folders that are missing or unreadable and keeps their games.
- The command line no longer ends in a raw traceback: Ctrl+C exits 130, a closed pipe (`rpgrimoire list | head`) exits 141 silently, file-system errors print one line and exit 1, and any other unexpected error is logged and reported once (`RPGRIMOIRE_DEBUG=1` restores tracebacks). Characters the terminal's encoding cannot show are escaped instead of raising `UnicodeEncodeError`, while Shift-JIS bytes still pass through.
- The launcher log is rotated at 5 MiB (`rpgrimoire.log.1`) and an unwritable log no longer aborts a launch. A damaged cover image no longer aborts `rpgrimoire scan`; a failed save when adding a library folder in the window is shown instead of raising in a Qt slot.
- `install.sh` stops with a clear message when `pacman` is missing; `rpgrimoire` explains a missing `python3`.

- Audio files whose names contain a full-width space (U+3000), a no-break space or another space separator were skipped as "invalid name" and never converted, for mkxp-z and EasyRPG alike; only control characters, line separators and backslashes are rejected now. The same character is accepted when recovering CP437-misdecoded Shift-JIS asset names.
- An empty or non-UTF-8 `.codec` cache record (power loss, partial copy) made the file "inconclusive" for ever, or aborted the whole audio preparation with `UnicodeDecodeError`; damaged records are now probed again and rewritten.
- Scratch folders left in the audio cache by a killed converter and `session-*` folders left by a killed launcher were never removed. They are swept at the next launch: converter folders after an hour, sessions once the owning process is gone (a marker file records it), and sessions without a marker after a day. Links inside a session are removed, never followed into the game.
- mkxp-z audio mapping: a failing hard link (cache and session on different filesystems) aborted the whole preparation and silently launched with the original files; the converted WAV is linked symbolically instead (mkxp-z allows symlinks by default).
- `audio.force` entries now match regardless of case, `\` versus `/` and a leading `./`, and an entry that matches no file is reported instead of being ignored silently.
- A configured `soundfont` that no longer exists (unmounted disk, deleted file) disabled MIDI silently even with `audio.auto_soundfont`; the automatic lookup now takes over, and `audio-check`, `diagnose`, the launch log and `doctor` say why the configured file was rejected. `doctor` has a new Audio section (SoundFont, ffmpeg, ffprobe).
- The "3 sound failures" hint for EasyRPG ignored music: the Player reports BGM failures as `Couldn't play BGM X. Format not supported`, which the output monitor did not count.
- The mkxp-z audio mapping script raised `ArgumentError` for an Audio name that is not valid in its encoding (for example a Shift-JIS name tagged UTF-8) instead of passing it to mkxp-z unchanged.
- Runner archive extraction no longer fails on Python versions without tar extraction filters (before 3.11.4); paths, links and device files that escape the target folder are rejected on every version.
- In-game cheat tool (RGSS and NW.js): non-UTF-8 hero or item names, cheat actions with no game loaded, and variables holding text no longer disable the tool or write NaN. The toolbar Reset icon now closes the toolbar, and windows that fail while being built are disposed instead of staying on screen.
- Runner downloads (`doctor --net`, managed video Player): a connection that closed early was reported as a finished download and the truncated file was cached; it is now checked against Content-Length, written to a private temporary file and moved into place atomically (a previous good archive is kept on failure). A truncated or corrupt `.tar.gz`/`.tar.xz` no longer crashes with `EOFError` and is discarded and downloaded again; `http.client` errors are handled.
- The managed video Player folder (`runners/easyrpg-video`) and half-installed `.stage-*` folders are no longer found by the generic runner lookup, which had turned the managed build into the regular EasyRPG for every game and bypassed its integrity check.
- An empty or truncated `nwjs-mv/fonts.conf` (interrupted write, or a second MV game starting while it was written) is rewritten atomically; it used to be kept forever and made the MV runtime abort.
- Wine: an empty `wine.prefix` no longer resolves to the current directory; the default prefix is used.
- EasyRPG `encoding` accepts full-width digits (Japanese IME), spaces and `cp932`/`windows-932`; the Flatpak command line gets the same normalised value.
- `.rpglengine` saved with a UTF-8 BOM is honoured.
- Cutscene bridge: movie files whose on-disk names are raw Shift-JIS bytes are found even when a character ends in 0x5C (the name used to be cut there like a folder separator).
- Running two games at once: `rpgrimoire run` now merges only its own launch record into the freshly read index under a lock, so a game that finishes later no longer erases the play count, last-played time or edits of another game.
- A game's output is still drained when the log cannot be written (disk full) or the output monitor fails; the pipe used to be closed and the game died of SIGPIPE.
- The temporary NW.js package made for the speed tool (`rpgrimoire-speed-*` in the cache) is removed when the game exits instead of accumulating.
- mkxp-z: a game folder that is not valid UTF-8 is no longer written to `mkxp.json` as a lone-surrogate escape (this assumed mkxp-z would use its working directory, which is wrong; see the gameFolder entry above); other non-UTF-8 settings fail with a clear message. An mkxp-z installed in a folder RPGrimoire cannot write to (for example `/usr/bin`) now falls back to the next runner with a log message instead of failing with "Permission denied".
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
