# Changelog

## Órbita · em revisão

- Navegação horizontal, palco persistente e lista em colunas.
- Configurações por tarefa; paleta filtrável e indicadores de operação.
- Sem alterações em runners, scripts de jogo ou formato do catálogo.

## [Unreleased] — Noctis

- Qt: async thumbnail jobs, two-tier cache, uniform painted cards, generated mountain covers and a direct play target. No changes to game scripts or runners.
- Lavender replaces amber without breaking old keys. Added high contrast, category headings and theme preview in Preferences.
- Expanded keyboard registry, conflict exchange and view navigation. Updated brittle 13-editor assertion to check the registry. The ellipsis on unstarred covers was decorative and is removed; right-click and Commands remain.
- Offscreen benchmark and tests. See docs/ATLAS.md for limits.

## [Unreleased] — Atlas

- Experimental native command, inventory, shop and message windows for RGSS and NW.js. Seven toolbar actions, repeat and automatic scrolling. Tested with stubs, not real games. See docs/CHEATS.md for removed legacy actions and limitations.

- Qt library with list/grid, search, filters, favorites, aliases, details and user covers.
- Index-only removal with confirmation and persistent exclusions. Background scan and cancellation in Qt.
- Searchable settings, game overrides, local diagnostics, shortcuts and command palette.
- Unique atomic XDG writes, nested validation and supervised sessions. No detection or runner algorithm changes. See [limits](docs/ATLAS.md).

Notable changes per release. The current code version is defined in `rpglaunch/__init__.py` (`__version__`).

## [0.1.8] - 2026-12-20

The tag `v0.1.7` pointed to `e82a8eb` ("Versao 0.1.7"). Three commits landed on `main` after that tag (Win32API preload for VX Ace, native XP/VX runner support with audio preparation/diagnostics, and the EasyRPG Flatpak backend), followed by the `revisao-mkxp` branch (RGSS script-pack reader, FMOD/Ruby compatibility work and tooling). All of that work is part of this `0.1.8` release.

### Added

- Native runner default on mkxp-z 2.4.0 for XP and VX as well as VX Ace (`rgssVersion` 1, 2 and 3 in `mkxp.json`).
- RGSS `vxace_compat.rb` preload (in-memory only):
  - restricted Win32API emulation (`Factory`): keyboard state (`GetAsyncKeyState`, `GetKeyState`, `GetKeyboardState` with frozen-buffer protection and one-time log notice), `GetTickCount`, `timeGetTime`, `GetSystemMetrics`, `GetClientRect`, `FindWindow`/`FindWindowA`, and opt-in mouse position (`mkxp.mouse` set to `"client"`).
  - clear runtime failure (`Failed loading ...`) for non-whitelisted calls in Windows system DLLs instead of trying to load them; per-session post-exit error hints in `mkxp_errors.py` without automatic Wine retries.
  - Zeus fullscreen wrapper using `Graphics.fullscreen`/`Graphics.scale` (`mkxp.zeus`).
  - Ruby shims only when missing (`Array#nitems`, `Array#choice`, `Hash#index`, `Object#type`, `File.exists?`, `Dir.exists?`), logged once per process on first use and preserving existing implementations.
  - FMOD fallback to native RGSS `Audio`: RGSS Linker / FMOD Ex groups (`mkxp.linker`, `"auto"` by default), `FMOD Ex Audio` / `Audio (Fmodex)` wrappers, standalone `FModEx Library` and non-standard layouts via a module-aware attempt (`plan_audio`), plus a `FMod.bgm_position`/`FMod.bgs_position` bridge to `Audio.bgm_pos`/`Audio.bgs_pos` for remaining consumers.
  - `LOOP_TABLE` literal entries reported in the log as discarded (tags unverified); no loop-point conversion claimed.
- Read-only offline inspection tools for **loose** script packs (`Scripts.rxdata`, `Scripts.rvdata`, `Scripts.rvdata2`, restricted Marshal 4.8 reader in `script_pack.py`):
  - `./rpgl diagnose <path>` (Game.ini, mkxp profile, `.dll`/archive names, loose script Win32API lines via `--show`, and audio inspection; exit code 2 on partial inspection).
  - `./rpgl audio-check <path>` for loose audio formats/codecs without running the game or converting.
  - `python3 rpglaunch/script_pack.py <Scripts.rxdata> --show 0`.
  - `python3 -m rpglaunch.win_preflight <loose Scripts files or folders>` simulating the default preload profile on host MRI Ruby AST (`RubyVM::AbstractSyntaxTree`), classifying calls as `ACEITO`, `TROCADO`, `RECUSADO`, `CONDICIONAL`, `DINÂMICO`, `AVISO` or `PARCIAL`.
  - `python3 -m rpglaunch.ruby_scan` (Ripper-based legacy Ruby / RGSS call scanner).
  - `python3 -m rpglaunch.loop_audit` (optional `mutagen` Ogg Vorbis `LOOPSTART`/`LOOPLENGTH` audit with `--expected` JSON).
- Per-game profile overrides in `config.json` under `profiles.<gid>` for the `mkxp`, `audio` and `easyrpg` groups (`profiles.py`).
- EasyRPG Flatpak backend (`easyrpg.backend` = `"auto"`, `"system"` or `"flatpak"`), per-process sandbox arguments (game writable for saves, RTP read-only, SoundFont handling) and optional Sound-format warning monitor (`easyrpg.warn_formats`); no automatic backend switching.
- Audio preparation: format probing with `ffprobe`, PCM/WAV conversion to cache (`~/.cache/rpglaunch/audio/v1`) and temporary per-session overlays/mappings (`audio_map.rb`), SoundFont discovery/MIDI configuration, and optional tracker rendering via external tools; original audio files are not overwritten.
- Movie normalization for RM2000/2003 `.avi` files on the **Wine** runner (`movies.normalize`), keeping backups in `<game>/.rpgl/movies-original/` by default.

### Fixed

- `33ee715` regression: FMOD Ex 1.5 (Hiretsukan) sections that read `Looptimes.txt` via `File.open(path, "r")` were rejected by `mixed?`. Literal read-only `"r"`/`"rb"` opens (simple single-line argument form) are now allowed, while write modes, modeless open, `File.write` and `File.delete` remain refused. Refused FMOD libraries log `FMOD não substituído: seção mista (...)` with the trigger.
- FMOD refusals from the module-aware fallback are surfaced in the runtime failure message instead of a bare Win32 error, so offline log review shows why a section was left intact.
- `win_preflight` now exits with code `2` when a `RECUSADO` call remains (previously only `DINÂMICO`, `CONDICIONAL` or `AVISO` set the non-zero flag, masking `RECUSADO`-only packs). Covered in existing tests without changing the test count.
- `win_preflight` / shim interactions on `Object#type` documented consistently (`Object#type` returns `self.class` when the legacy method is absent).

### Known issues carried into 0.1.8

- Offline readers (`script_pack.py`, `diagnose` script listing, `ruby_scan`, `win_preflight`) do **not** open `.rgssad`, `.rgss2a` or `.rgss3a` archives. Runtime preload on mkxp-z works on packed games because mkxp-z unpacks scripts in memory before preload.
- `library.merge` drops games added to the index via `run <path>` outside `library_paths` when a later `scan` runs.
- Native `Audio` fallback does not reproduce FMOD `LOOP_TABLE` loop points or FMOD-specific effects; complex scripts mixing FMOD with game logic can still need `--runner wine`.
- `./rpgl run "<name with dots>"` looks up indexed `name` (`pretty_name` turns `.` into spaces), not `Game.ini` `Title`; use a folder path or `./rpgl list` names/`gid`s. `install.sh` omits optional `ruby`, `python-mutagen` and `flatpak`, and Kawariki `mkxpz_urls` in `config.py` are marked not verified.
- Code messages and documentation mix English and Portuguese.

### Validation record (measured, not assumed)

- Real game (maintainer machine, reported): **Final Fantasy Friendship v0.2** (RPG Maker XP, `RGSS104E.dll`, Hiretsukan FMOD Ex 1.5 script #0 `"FModEx Library"` packed inside `Game.rgssad`) runs with `runner=mkxpz` and preload active after commit `3bd9b28`. Consumer sections use `FMod` positions covered by the position shim. Campaign completion, save/load round-trips, loops and full battle flow were not exhaustively compared against Windows.
- Other engines (unchanged scope): RM2000, VX Ace, MV (1.6.1 game) and MZ were tested with real games previously; **no real RM2003 or RM VX game has been tested yet**.
- Unit suite at `3bd9b28` before release prep (maintainer machine): `Ran 154 tests`, `OK (skipped=1)` (Ruby present; `mutagen` absent, skipping the Vorbis tag test).
- Unit suite executed by `preparar-v0.1.8.sh` on the maintainer's machine before the release commits were made:

```text
command: python3 -m unittest discover -s tests
Ran 154 tests in 1.988s
OK (skipped=1)
```

## [0.1.7] - 2026-12-19

- Tag `v0.1.7` on commit `e82a8eb` ("Versao 0.1.7"; `__version__` bumped to `0.1.7`).
- Release notes recorded: technical audit fixes (14 fixes).
- Later work on `main` and `revisao-mkxp` is released in `0.1.8` rather than moving this tag.

## [0.1.6] - 2026-12-10

- Permanent runner overrides (`set-runner`, `clear-runner`) and override display in `list` / `list --json`.
- Strict indexed-game resolution for commands that modify the library; actionable `doctor` diagnostics; `doctor --net` downloads only missing managed runners.
- 80 unit tests passing at that milestone; base code and main docs in English.

## [0.1.5] - 2026-12-10

- Initial tagged baseline (`c08c7c3`): runner policy for seven RPG Maker engines, 60 unit tests, first real-game checks (RM2000 on EasyRPG, one VX Ace on Wine override, MV 1.6.1 on dedicated NW.js 0.29.4, MZ on NW.js).
