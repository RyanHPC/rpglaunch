# Project Status

Last updated: 2026-12-20.

For the version number, check `rpglaunch/__init__.py` (`__version__`) or `CHANGELOG.md`. This file intentionally does not repeat a hardcoded version number or test count that gets stale on the next commit.

## Goal

A Linux launcher for RPG Maker games that detects the engine, picks a native runner first, prepares runtime/audio settings and allows per-game runner overrides.

## Real-game coverage (measured through the launcher)

| Engine | Default runner | Real game opened | Scope / caveat |
|---|---|---|---|
| RPG Maker 2000 | EasyRPG Player | Yes | System EasyRPG validated. Flatpak backend exists; audio inside Flatpak still needs real-game confirmation. |
| RPG Maker 2003 | EasyRPG Player | No | Detection, launch plan and unit tests only. |
| RPG Maker XP | mkxp-z 2.4.0 | Yes (1 game) | `Final Fantasy Friendship v0.2` runs with mkxp-z and the preload replacing Hiretsukan FMOD Ex 1.5 with native `Audio` (commit `3bd9b28`). Full campaign, save/load and loop-point equivalence not audited. |
| RPG Maker VX | mkxp-z 2.4.0 | No | Detection, launch plan and unit tests only. |
| RPG Maker VX Ace | mkxp-z 2.4.0 | Yes | Tested; one game keeps a saved Wine preference. |
| RPG Maker MV | Dedicated NW.js 0.29.4 | Yes | Tested on an MV 1.6.1 game; very old MV or native `.node` plugins can differ. |
| RPG Maker MZ | NW.js (managed/system) | Yes | Tested with a real game. |

## Decisions kept

- RM2000/2003 default to EasyRPG even with videos, because Wine failed DirectDraw scaling on the maintainer's XWayland+NVIDIA system. Wine stays an override.
- RGSS defaults to mkxp-z; Wine is a manual override or fallback when mkxp-z is missing. Wine is never launched automatically as a retry after a script/DLL failure.
- MV uses dedicated NW.js 0.29.4 (never generic `nw` on `PATH` unless configured via `runner_paths.nwjs_mv`). MZ uses NW.js (managed copy or system `nw`).
- Window manager / compositor rules are out of scope.
- Compatibility edits to scripts happen in memory through preload or temporary overlays, never by rewriting `Scripts.*` or `Game.rgssad`.

## Delivered in the v0.1.8 release cycle

- mkxp-z on XP, VX and VX Ace with `mkxp.json` managed next to the binary, per-user lock (`mkxp.lock`) for supervised sessions, backup/restore of `mkxp.json` and `gameFolder` pointing to the real game.
- `vxace_compat.rb` preload for VX Ace and XP/VX (`mkxp.win32_compat` + `mkxp.legacy_rgss`, both `true` by default): restricted Win32API emulation, opt-in mouse coordinates, Ruby 1.8 shims (`Array#nitems`, `Array#choice`, `Hash#index`, `Object#type`, `File.exists?`, `Dir.exists?`), Zeus wrapper, FMOD fallback to native `Audio` (`FMod` positions bridge, FMOD Ex Audio wrappers, standalone library and module-level `plan_audio`, RGSS Linker groups) and `LOOP_TABLE` warning.
- Read-only offline inspection of **loose** `Scripts.rxdata` / `Scripts.rvdata` / `Scripts.rvdata2` (`script_pack.py` with Marshal/size limits), `./rpgl diagnose` (`--show`), `./rpgl audio-check`, `ruby_scan` (Ripper), `win_preflight` (MRI AST simulation) and `loop_audit` (optional `mutagen`).
- Per-game settings profiles in user `config.json` (`profiles.<gid>` merging `mkxp`, `audio` and `easyrpg` keys).
- Audio probing and cache-based conversion, SoundFont/MIDI wiring, tracker rendering, RTP directory handling and post-exit mkxp-z error hints (`mkxp_errors.py`).
- Wine-side RM2000/2003 `.avi` transcoding with backup (`movies.py`, only when runner is Wine), reversible lowercase symlinks for NW.js (`casefix.py`, on `nwjs`/`nwjs_mv`).
- EasyRPG Flatpak backend (`easy_backend.py`) and per-game `runner_paths` overrides.
- First real RPG Maker XP game running on mkxp-z with FMOD Ex replaced in memory (`Final Fantasy Friendship v0.2`, fixed in `3bd9b28`).
- `win_preflight` exit-code policy aligned with its printed verdicts (`RECUSADO` also yields exit code 2), plus `.gitignore` coverage for RPG Maker data extensions (`*.rxdata`, `*.rgssad`, etc.).

## Still open / known issues

1. **Packed archives offline:** `.rgssad` / `.rgss2a` / `.rgss3a` are not opened by `script_pack.py`, `diagnose` script view, `ruby_scan` or `win_preflight`. A local prototype (`rgssad_scripts.py`, developed locally outside the repository and not shipped in this release) extracted `Scripts.rxdata` from one real RMXP `Game.rgssad` (validated Marshal `\x04\x08` header) and passed synthetic v1/v3 round-trip tests. It still needs code review, size limits, tests and integration before shipping.
2. **`library.merge` drops out-of-path games:** games added to `library.json` by `run /abs/path` outside `library_paths` survive the run, but are dropped by a later `./rpgl scan` (CLI or GUI).
3. **Real VX and RM2003 smoke tests missing** (and XP tested on only one game so far).
4. **EasyRPG Flatpak not proven with real audio/saves yet** (its own doc says synthetic tests do not validate sound).
5. **`doctor --net` mkxp-z URLs** in `config.py` are marked `NOT verified` (Kawariki release URLs). `install.sh` also omits `ruby`, `python-mutagen` and `flatpak`.
6. **Language mix:** main README and main docs are English, while several runtime messages and three deep-dive docs are Portuguese.

## Never commit

- Games, extracted `Data/Scripts.*` files, `.rgssad` archives, RTP data or saves.
- Full proprietary game scripts copied into test fixtures (keep test snippets minimal and synthetic).
- Wine prefixes, downloaded runner binaries, AppImages, caches, screenshots, logs or local `library.json` / `config.json` copies.

`.gitignore` ignores RPG Maker script/pack extensions as well as binaries and caches, but do not rely on it blindly — check `git status --short` before `git add`.
