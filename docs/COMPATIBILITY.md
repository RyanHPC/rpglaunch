# Compatibility Notes

Last updated: 2026-12-20.

For the code version number, check `rpglaunch/__init__.py` (`__version__`) or `CHANGELOG.md`. Measurements come from the maintainer's machine (Arch-based Linux, Wayland with XWayland, Intel + NVIDIA, glibc 2.44), with the addition of one RMXP real-game run reported after the `3bd9b28` fix.

## What the status words mean

- **Real game (verified scope stated):** a real game was opened through RPGLaunch on mkxp-z/EasyRPG/NW.js/Wine. Where only opening/starting was verified, this document says so instead of implying full completion.
- **No real game:** only engine detection, launch plan (`--dry-run`), configuration and synthetic/unit tests were verified for that engine. Synthetic packs do not prove that a real game boots.

## Summary

| Engine | Automatic runner | Alternative | Status |
|---|---|---|---|
| RPG Maker 2000 | EasyRPG Player (`easyrpg.backend: "auto"`) | Wine (manual override or fallback when EasyRPG missing) | Real game tested (system EasyRPG); Flatpak backend still needs audio verification on real games |
| RPG Maker 2003 | EasyRPG Player | Wine (override/fallback) | No real game tested yet |
| RPG Maker XP | mkxp-z 2.4.0 | Wine | 1 real game runs (`Final Fantasy Friendship v0.2`, FMOD Ex 1.5 replaced by native `Audio`); deep gameplay/loop audit pending |
| RPG Maker VX | mkxp-z 2.4.0 | Wine | No real game tested yet |
| RPG Maker VX Ace | mkxp-z 2.4.0 | Wine | Real game(s) tested; one game prefers a saved Wine override |
| RPG Maker MV | Dedicated NW.js 0.29.4 | Wine (manual); system NW.js 0.120 not recommended for old MV | Real MV 1.6.1 game tested |
| RPG Maker MZ | NW.js (managed in `runners/nwjs` or system `nw`) | Wine (manual) | Real game tested |

## Overriding the automatic runner

- **GUI:** right-click a game → `Force runner` (`Automatic`, `EasyRPG`, `mkxp-z`, `NW.js`, `NW.js MV`, `Wine`). Saved in the library index. The GUI runs games through the supervised `launcher.run` on a thread, so the mkxp-z lock and post-exit checks apply there too.
- **Temporary CLI override (one run only):** `./rpgl run /path/to/game --runner wine` (choices: `easyrpg`, `mkxpz`, `nwjs`, `nwjs_mv`, `wine`). `--runner` is restored in `finally` before updating the saved index entry, so it does not become permanent.
- **Saved CLI override (indexed games only):** `./rpgl set-runner <indexed-game> wine` and `./rpgl clear-runner <indexed-game>`.
- `./rpgl list` prints `override=...` and `./rpgl list --json` includes `runner_override`.
- `./rpgl run` accepts either an indexed `gid`/`name` (`_select_indexed_game` matches exact `gid`, unique `gid` prefix, exact `name` or unique partial `name`) **or** an existing directory path. If the argument is not an existing directory, it only searches `library.json`.
- Indexed `name` is derived from the folder name (`pretty_name`: `_` and `.` become spaces). A folder `Final Fantasy Friendship v0.2` is named `Final Fantasy Friendship v0 2` in the index; it is not named after `Game.ini` `Title`.
- **Known index issue:** `library.merge` returns only `scan()` results from `library_paths`, keeping metadata (`runner_override`, play counts, etc.) only for entries also found by the scan. A game run via `/abs/path` outside `library_paths` is written to `library.json` after `run`, then dropped by the next `./rpgl scan` or GUI `Scan`.

## Wine policy and Wine prefix

- `wine.enabled` (default `true`) controls whether `available_runners` exposes Wine as an automatic fallback when native runners are missing. Set `wine.enabled: false` to forbid that fallback too; manual `--runner wine` or saved overrides only pick an available runner (`runners.choose` checks `available.get(override)`).
- RPGLaunch never retries a failed game automatically under Wine. After an mkxp-z run exits, `mkxp_errors.py` inspects only the new part of `~/.local/state/rpglaunch/rpglaunch.log` (last up to 512 KiB from session start) and prints hints (including `run <gid> --runner wine` for recognized Windows dependency errors) for you to run manually.
- Default Wine prefix: `~/.local/share/rpglaunch/wineprefix` (`wine.prefix` in config), `WINEDEBUG=-all` by default, `WINEESYNC=1` when `wine.esync` (default `true`) and `wine.locale` when set. Runs the game's `RPG_RT.exe` (RM2000/2003) or `Game.exe` (RGSS).

## RPG Maker 2000 / 2003 (EasyRPG, Flatpak, AVI)

- EasyRPG does not play `.avi` cutscenes it lacks decoders for; it skips them and continues. On the EasyRPG runner, `launcher.py` does not transcode videos, so video files are left untouched on disk.
- Why Wine is not the default for games with videos on the maintainer's system: `RPG_RT.exe` failed DirectDraw resolution changes on XWayland+NVIDIA and appeared tiny in the corner of a black screen (measured on `Burial`, RM2000, 2026-12-09; F4, window flags, virtual desktop, gamescope and cnc-ddraw did not fix it there). Results on other setups may differ.
- **`movies.normalize` (default `true`) runs only on the Wine runner for RM2000/2003 with movies** (`launcher.py` check). If a `.avi` codec is in the `NEEDS_TRANSCODE` set (`movies.py`: Indeo 2–5, SVQ1/SVQ3, VP3/VP5/VP6, FLV1, Theora, TrueMotion, etc.) and the file is a regular `.avi` (not symlink), it is converted with `ffmpeg` to MPEG-4 `DX50` (plus MP3 audio if an audio stream exists), validated with `ffprobe`, and replaces the original file in place. With `keep_originals: true` (default), the original is copied first into `<game>/.rpgl/movies-original/<name>` (never overwritten). Set `"movies": {"normalize": false}` to turn this off.
- **`easyrpg.backend`:** `"auto"` (default) uses native `easyrpg-player` first and Flatpak `org.easyrpg.player` only if native is missing; `"system"` requires native; `"flatpak"` requires Flatpak (`easy_backend.py`). A Wine override still takes precedence over EasyRPG backend selection in normal runner choice when Wine is forced. In `launcher.prepare`, if the engine is LCF, EasyRPG is unavailable and `easyrpg.backend` is not `"auto"`, launch is refused with an explanatory reason rather than silently falling back inside that branch.
- **Flatpak sandbox (`docs/EASYRPG_FLATPAK.md`, Portuguese):** per-run `--filesystem` flags are passed on the `flatpak run` command (no global `flatpak override`): game path read/write (saves), prepared project/cache read-only when used, RTP paths read-only if under allowed home paths (paths under `/usr` are refused by `sandbox()` with a note — put RTP in `~/.local/share/rpglaunch/rtp/{2000,2003}` or home). Real-game audio inside Flatpak is **not yet verified by real-game tests** in this release.
- **`easyrpg.encoding`** (default `""`): decimal strings like `"932"` add `--encoding 932` (Shift-JIS/CP932). Only use when content really is CP932; it does not repair already-corrupted filenames from extraction.
- **`easyrpg.warn_formats`** (default `true`): on native supervised runs, after 3 `Warning: Sound ... Format not supported` lines, logs a one-time-per-process hint suggesting Flatpak when Flatpak is installed. It never switches backends by itself.

## RPG Maker XP / VX / VX Ace (mkxp-z 2.4.0)

### Launch environment and `mkxp.json`

- mkxp-z 2.4.0 is looked up via `runner_paths.mkxpz`, `~/.local/share/rpglaunch/runners/` (including AppImage hints), `PATH` (`mkxp-z`, `mkxp-z.x86_64`, `mkxp`). `./rpgl doctor` reports what is found.
- RTP: `provision.rtp_dirs()` checks `~/.local/share/rpglaunch/rtp/xp` (or `vx`, `vxace`) for RGSS and `/usr/share/easyrpg/rtp/{2000,2003}` plus user dirs for LCF. mkxp-z `mkxp.json` gets `"RTP"` with the selected RTP folder when one exists. RPGLaunch does not install RTP for you (`doctor` shows RTP paths).
- `mkxp.json` is written **next to the mkxp-z executable** (because this binary reads it from its own directory), not inside the game directory. `gameFolder` points to the real game folder and `rgssVersion` is `1` (XP), `2` (VX) or `3` (VX Ace). During a supervised run, a previous `mkxp.json` is backed up to a temp file and restored in `finally`; on restore failure the log tells you which backup file to restore manually. Symlinked `mkxp.json` is refused.
- One supervised mkxp-z run at a time (`~/.local/state/rpglaunch/mkxp.lock`). `--dry-run` neither writes `mkxp.json` nor runs the session audio scan.
- On GLX-limited setups, `mkxp.force_egl` (`true` by default) sets `SDL_VIDEO_X11_FORCE_EGL=1`. Known graphics tradeoff: custom fonts included in games can look smaller/lower quality under mkxp-z on some setups; `mkxp.font_sub` can map font families to fonts available to mkxp-z.

### Preload activation and Ruby shims

Preload `vxace_compat.rb` is put in `mkxp.json` (`preloadScript`) when:

`mkxp.win32_compat` (`true` default) is true AND (`engine == VX Ace` OR (`engine in (XP, VX)` AND `mkxp.legacy_rgss` true; default `true` in `config.py`)).

So by default preload is active on XP, VX and VX Ace under mkxp-z. Preload startup logs `RUBY_DESCRIPTION` (`[rpgl] runtime: ...`), which tells you the Ruby embedded in mkxp-z — host `ruby -v` is not evidence of that version.

Ruby compatibility methods added only when absent (public, protected or private existing methods win), logging `[rpgl] Ruby shim: <name>` once per method per process on first use:

| Method | Behavior when installed by preload |
|---|---|
| `Array#nitems` | counts non-nil elements (`count { !nil }` equivalent) |
| `Array#choice` | `sample` (random item, `nil` when empty) |
| `Hash#index` | `Hash#key` (value → key lookup, returns `nil` when absent) |
| `Object#type` | `self.class` (needed by Equipment Multislots and older scripts) |
| `File.exists?`, `Dir.exists?` | forward to `exist?` |

Game sections loaded later can still override methods defined by the preload.

### Win32API policy (`mkxp.win32_compat` + preload)

The preload replaces `Win32API.new` with `Factory.new`, which returns small Ruby objects responding to `call` and `Call`, logs each recognized `Win32API.new(dll, fn)` pair it sees in scanned sections (`dll!fn` log lines), and refuses unsupported Windows-system functions with a `RuntimeError` message containing `Failed loading <dll>!<fn> ...`.

Allowed by default (`SAFE` in `vxace_compat.rb` — comparison is case-insensitive and accepts `.dll` suffix):

- `user32`: `getasynckeystate` / `getkeystate` (mapped to `Input.pressex?`), `getkeyboardstate` (writes 256 bytes into a mutable String buffer; frozen or too-short buffers return `0` safely and log `buffer congelado` once), `getsystemmetrics` (`0` → display width, `1` → display height when `Graphics.display_width/height` exist; other indices raise), `getclientrect` (mutable ≥16-byte buffer filled with `[0, 0, Graphics.width, Graphics.height]`; frozen handled safely), `findwindow`/`findwindowa` (returns `1` only for title `"RGSS Player"`, else `0`).
- `kernel32`: `gettickcount` (monotonic clock in milliseconds masked to 32 bits).
- `winmm`: `timegettime` (same monotonic milliseconds source).

Opt-in via `"mouse": "client"` in `mkxp` (or per-game `profiles.<gid>.mkxp`): `GetCursorPos` and `ScreenToClient` using `Input.mouse_x`/`Input.mouse_y` into mutable ≥8-byte buffers (`RPGL_MOUSE=client`).

Everything else in `SYSTEM` DLLs (`kernel32`, `user32`, `gdi32`, `winmm`, `shell32`, `advapi32`, `ole32`, `comdlg32`, `ws2_32`, `shlwapi`, `ntdll`, `imm32`, `wininet`) is refused — including `LoadLibrary`, `mciSendString`, registry calls (`RegOpenKeyExA` etc.), `GetPrivateProfileString` outside the recognized RGSS Linker group, `ReadProcessMemory`/`WriteProcessMemory`, `ShellExecute` and `MessageBox`. Configured rules (`mkxp.functions` / internal `RPGL_RULES` mapping `dll!function` to constant values or `stub`) can supply explicit small stubs you deliberately choose for your own game setup (`runners.py` validates rule names and limits to ≤128 entries; see `tests/test_script_compat.py`).

What is **not** emulated: Windows registry, GDI, arbitrary DLL loading, DirectShow/MCI movie playback, `ShellExecute` and full keyboard state semantics (`GetKeyState` toggle bits are not simulated — both `getasynckeystate` and `getkeystate` query current press state via `Input.pressex?`).

### Zeus fullscreen (`mkxp.zeus`, default `true`)

Only when `mkxp.zeus` is enabled and a section matches the specific Zeus fingerprint (`zeus_fullscreen_update`, `CreateWindowEx`, `Graphics.load_fullscreen_settings` at end of non-commented/commented `src` match rules in preload), its section is replaced by `FULLSCREEN`: `Graphics` class methods `fullscreen?`, `fullscreen_mode`, `windowed_mode`, `toggle_fullscreen`, `ratio`, `toggle_ratio` and an `update` hook adding `F5` (toggle fullscreen) and `F6` (toggle ratio when not fullscreen, via `Graphics.scale`). Requires `Graphics.respond_to?(:fullscreen=)` and `Graphics.respond_to?(:scale=)`. Log line: `Zeus -> Graphics (F5/F6)`. Other fullscreen scripts using `Win32API` generally fall outside this rule and are refused.

## FMOD fallback to native RGSS `Audio`

Controlled by `mkxp.fmod_fallback` (default `true` → `RPGL_FMOD_FALLBACK=1` in the mkxp-z process environment). Preload logic also checks `defined?(Audio)` and `Audio.respond_to?(:bgm_play)`.

### Layouts handled

1. **RGSS Linker groups (`linker(pack)`)**
   - Looks for sections containing `RGSSLinker_Initialize` and groups with `Init_FmodEx` and `module Audio` + `FmodEx` + `bgm_play`, optionally plus a separate library section named with FMOD Audio name (`FMOD Ex Audio`, `Audio (Fmodex)` style regex `FMOD_AUDIO`).
   - Handled **atomically**: either the whole matched group is replaced (and logged `... Linker/FmodEx -> Audio nativo; sem API FMOD`), or nothing in the group is changed (`:linked` is still returned so the loose-section path does not partially replace linked parts).
   - `mode = mkxp.linker` (`"auto"` default; `ENV['RPGL_LINKER']` in preload): `"auto"` requires the known structure (`RGSS Linker.dll`, `GetPrivateProfileString`, `Kernel#load_module` definition, `load_module('RGSS FmodEx.dll', 'Init_FmodEx')`, `FmodEx.init(32)` and recognized section names) and rejects mixed sections containing game logic (`mixed?(s, fmod)`); an explicit list of indices in `mkxp.linker` (passed as an index list to `RPGL_LINKER`) matches a chosen group. Refusals log the reason (`@linker_error`) including section numbers to inspect.

2. **Standalone FMOD Ex library + Audio override (`inspect_pack`)**
   - `fmod_library?(name, code)` requires `code` to include `Win32API`, match `fmodex.dll` or `fmodex64.dll` (case-insensitive), mention `LoadLibrary`, mention `System_Create` or `FMOD_System_Create`, and have `name` matching `FMOD_NAME` (`fmod` or `fmodex` with optional space, plus optional `library` or `audio` suffix, e.g. `FModEx Library`, `FMOD Ex Audio`, `fmod`).
   - Skips sections starting with `rgss_main`, `class Scene_`/`class Game_`, `module DataManager` or `$scene =` and sections failing `!mixed?(code, true)`. When accepted, `row[3]` is emptied in memory and logged as `FMOD -> RGSS Audio; extended features unavailable`.
   - Audio-only override sections named with `FMOD_AUDIO` (`module Audio` + `FMod`/`FModEx` + `bgm_play`, not mixed) are also emptied and logged `FMOD Audio override -> RGSS Audio` when `fmod` was replaced (or via `plan_audio` handling below).
   - `plan_audio` (called after `linker(pack)` and before the classic loop, skipped for linked packs) handles non-standard names/layouts using MRI `RubyVM::AbstractSyntaxTree` on top-level `module` nodes when classic recognition doesn't already cover all candidates cleanly: blanks recognized `FModEx` library, `FMod` bridge and `Audio` wrapper modules with spaces (preserving line count and sibling classes) only if a single library signature exists, no FMOD references remain outside replaced ranges and no other section references `FMod`/`FModEx` unexpectedly. Any exception refuses that plan (`plan_audio` returns affected indices logged via `@audio_notes`, or empty plan on clean classic layout).

3. **Hiretsukan FMOD Ex 1.5 with `File.open` for loop table (`3bd9b28`, real case `Final Fantasy Friendship v0.2`)**
   - Layout: section #0 `"FModEx Library"` holds `FModEx` (`LoadLibrary('fmodex.dll')`, `System_Create`), `FMod` (reads `Audio/BGM/Looptimes.txt` via `File.open(..., "r")`) and `Audio` override together; consumers in game scripts call `FMod` positions (`Game_System` / `Scene_Map`, including `Scene_Battle` extensions).
   - Before `3bd9b28`, `mixed?` refused **all** `File.open`. That came from `33ee715` and caused section #0 to run natively in mkxp-z and abort at `kernel32.dll!LoadLibrary` (line 253 in preload, failing inside script line 256).
   - Now `FILE_READ` strips simple literal read-only calls matching `File.open(` + simple arg (no commas, parentheses or newline inside arg) + `, "r"` / `"rb"` / `'r'` / `'rb'` + `)` before mixed checks.
   - Still refused by `mixed?(s, true)`: other modules than `Audio`/`Kernel`/`FMod`/`FModEx` (case-insensitive for FMod/FModEx in the allowed module check), `class ...` at column 0 (indented `class DLL` inside `module FModEx` is fine for that rule), `rgss_main`, `require`, `require_relative`, `eval`, `load_module`, `Game_`, `Scene_`, `DataManager`, `Graphics.update`, `load_data`/`save_data`, `$game_`, `$scene`, `File.open` without allowed literal read mode (including `"w"`, `"a"`, `"r+"`, no mode, variable `mode`), `File.write`, `File.delete`.
   - For sections that do get emptied, `restore_positions` checks remaining non-comment/non-string script text for `FMod` references and writes `FMOD_POSITIONS` into the library section: a `module FMod` with `self.bgm_position` → `Audio.bgm_pos.to_f` and `self.bgs_position` → `Audio.bgs_pos.to_f`, rescuing errors to `0.0`. Logged as `FMod positions -> Audio.bgm_pos/bgs_pos`.

### When FMOD cannot be replaced

- Log lines list the section number and name (`##idx "name": ...`), found `Win32API` pairs, and for refused classic FMOD libraries `FMOD não substituído: seção mista (...)` with the specific matched token that blocked removal (truncated in log).
- If left intact, executing that script under mkxp-z usually raises at `Win32API.new('kernel32.dll','LoadLibrary',...)` (or a later FMOD call); the preload's `failure` message includes `RPGL_DIAG` (`./rpgl diagnose '<game>'`) and any `@audio_notes` hint for that section index.
- Practical fallback when FMOD features are essential: run that game with Wine (`./rpgl run /path/to/game --runner wine`, or save it with `set-runner` for an indexed game). You can also disable FMOD replacement per game via `"profiles": {"<gid>": {"mkxp": {"fmod_fallback": false}}}` (or globally `mkxp.fmod_fallback: false`).

### Loop points, positions and `LOOP_TABLE`

- `Audio.bgm_pos` / `Audio.bgs_pos` report **playback position** (seconds in mkxp-z's audio implementation), which is **not** an Ogg `LOOPSTART` loop point.
- Replacing FMOD discards `LOOP_TABLE` logic. Preload heuristically scans literal assignments (`LOOP_TABLE = { 'name' => [start, len], ... }`) and logs discarded entries (`LOOP_TABLE FMOD descartada (tags não verificadas)`) **without** evaluating them or verifying that the units match mkxp-z or that the pair is correct.
- mkxp-z loops Vorbis from `LOOPSTART` and `LOOPLENGTH` comments under its own strict rules (case-sensitive tag names, `LOOPSTART` non-zero, integer values, within decoded stream etc. — full rules and citations in `docs/audio-compat.md`, Portuguese). Do not convert `LOOP_TABLE` numbers to Vorbis tags blindly without checking units (ms vs samples/PCM frames and `-1` semantics differ between FMOD wrappers).

## Audio (formats, cache, SoundFont, audio-check)

`audio.py` inspects loose audio folders (`Audio/`, `www/audio/` or engine layout) and builds a per-session overlay in cache (`~/.cache/rpglaunch/session-*` in `~/.cache/rpglaunch/`, audio conversions in `~/.cache/rpglaunch/audio/v1/`). Original audio files on disk are not overwritten.

- Generally safe for mkxp-z: Ogg Vorbis (`.ogg`/`.oga` with Vorbis), MP3, and ordinary uncompressed PCM WAV (8/16-bit PCM stereo/mono in typical rates; check specific build support). WAVs encoded as **MS ADPCM** (`adpcm_ms` — several Final Fantasy Friendship SE files show this warning in `diagnose`) get flagged as **risk of codec/extension incompatibility**, not confirmed failure. Similarly `.wma` or unusual encodings need checking on your build.
- If a specific file stays silent or fails: run `./rpgl audio-check /path/to/game --runner mkxpz` first, then try forcing that file through conversion for one game only via `"profiles": { "<gid>": { "audio": { "force": ["Audio/SE/007.wav"] } } }`. `force` takes exact relative paths from the diagnostic (default `audio.force` is global across games, `profiles.<gid>.audio.force` replaces it for that game only). Conversion strips metadata — **do not force-convert looping Ogg BGMs without verifying loops still work**.
- Turn off audio preparation completely with `"audio": { "convert": false }` (also via `profiles.<gid>.audio`) to compare behavior when troubleshooting.
- Cache can be deleted in `~/.cache/rpglaunch/audio` with games closed; it rebuilds on demand and is invalidated by path, size and mtimes/ctimes.
- Case sensitivity: mkxp-z searches names case-insensitively with cache and handles extension differences per `audio.py` mapping (`audio_map.rb` normalizes slashes/case on aliases and forwards arguments to `Audio.*`). `audio.py` avoids guessing between ambiguous duplicate names with/without extension.
- MIDI (`MID`/`MIDI`) is handled by mkxp-z's FluidSynth backend only if compiled with FluidSynth (`runners.py` sets `midiSoundFont` in `mkxp.json` when `soundfont(cfg)` finds a `.sf2`). Explicit `soundfont` path in config wins if readable; with `audio.auto_soundfont: true` (default), `.sf2` files are searched in `~/.local/share/soundfonts`, `/usr/share/soundfonts` and `/usr/share/sounds/sf2` (preferring `default.sf2`, then `fluidr3_gm`/`generaluser` names). EasyRPG uses `--soundfont` when a valid readable `.sf2` outside `/usr` exists for Flatpak sandbox (or `easyrpg.soundfont`/`SDL_SOUNDFONTS` — see `runners.py` and `easy_backend.py` notes). SF2 does **not** decode WAV/MP3/Ogg.
- Tracker formats (`.xm`, `.it`, `.s3m`, `.mod`): `trackers.py` can render them to WAV using external tools (`ffmpeg`/`openmpt123`/`xmp` depending on availability/config; see `trackers.py` and `audio.py`) into cache. Rendered WAV loops from start (internal tracker loop points are not preserved).
- `audio-check` and `diagnose` use `ffprobe` on loose files; they do **not** decode files end-to-end, do not prove your installed mkxp-z build has a given decoder compiled in, and do not inspect `.rgssad`/`.rgss2a`/`.rgss3a` packed audio or RTP files. Neither tool starts the game or converts audio.

## RPG Maker MV and MZ (NW.js)

- MV default is **dedicated NW.js 0.29.4** (`nwjs_mv`), stored separately in `~/.local/share/rpglaunch/runners/nwjs-mv/` so generic lookup never mixes it with NW.js 0.120 (`NO_SYSTEM = {'nwjs_mv'}` in `provision.py` — the MV runner never falls back to a system `nw` from `PATH`, though `runner_paths.nwjs_mv` is respected). `./rpgl doctor --net` downloads `nwjs_mv_version` (default `0.29.4`) from `dl.nwjs.io` when missing.
- Why not NW.js 0.120 on old MV: version 0.120.0 aborted with `SIGABRT` on the measured MV 1.6.1 game (`Dearest Lucy`), and Wine hung at `Now Loading` there.
- Compatibility options passed for MV: `GLIBC_TUNABLES=glibc.rtld.execstack=2` (libnode needs executable stack), dedicated `FONTCONFIG_FILE` using DejaVu fonts (modern fontconfig aborted InitDefaultFont on Chromium 65), `--use-gl=egl` when `nwjs_mv.force_egl` (default `true`) and `--user-data-dir` per game (`~/.local/share/rpglaunch/nwjs-mv-profiles/`).
- MZ uses NW.js (`nwjs`): managed copy in `runners/nwjs` if present (or downloaded `nwjs_version`, default `0.120.0`) or `nw`/`nwjs` on `PATH`. MZ is never routed to the dedicated MV 0.29 runtime by default.
- **`casefix.nwjs`** (default `true`): on `nwjs`/`nwjs_mv` only, creates lowercase symlinks next to mixed-case files/folders in `img`, `audio`, `data`, `fonts`, `movies`, `js` (and `www/...`) and appends paths to `<game>/.rpgl/links.rpgl-case`. Existing names/links are not overwritten and original files are not renamed. `casefix.undo(game_root)` in `rpglaunch/casefix.py` removes symlinks listed in that registry (not exposed as its own CLI flag in `cli.py` at this release).
- MV/MZ native plugins (`js/plugins/*.node`) compiled for a different NW.js/Node ABI are **not** handled by Wine or mkxp settings; `diagnose` lists plugin `.js` filenames present (not necessarily enabled). Old MV with native plugins may need a matching runtime or Wine.

## Offline static tools (`script_pack`, `win_preflight`, `ruby_scan`, `loop_audit`)

All are safe to run on game script files **without launching the game**:

- **`script_pack.py` / `script_pack.sections`:** pure Python restricted Marshal 4.8 reader for loose `Scripts.rxdata` / `Scripts.rvdata` / `Scripts.rvdata2` arrays of `[id, name, zlib_data]`. Rejects extra tags (`o`, hashes with objects etc. — accepts nil, bools, fixnum/bignum, symbols, strings, arrays, ivar/encoding wrappers for metadata), limits nesting (`24`) and objects (`250,000`), caps file size (32 MiB), section uncompressed size (4 MiB) and total uncompressed (64 MiB), checks zlib completeness (`eof`, no trailing `unused_data`) and converts text via UTF-8 with CP932 fallback (`\ufffd` replacement possible on undecodable bytes).
  - `python3 rpglaunch/script_pack.py /path/Scripts.rxdata` prints up to 16 marked lines per section for Win32API/Fmod/load_module/Audio/APPDATA/process-memory/cursor/MCI/movie keywords.
  - `--show 0` prints every line of section `0` (can take several indices: `--show 0 4`).
- **`./rpgl diagnose /path --show 0`:** calls `script_pack.report` with only the indices listed after `--show` printed in full (`script_pack.report` checks `str(i) in show`), so to print multiple full sections pass them as supported by `./rpgl --help` — running `python3 rpglaunch/script_pack.py "$pack" --show 0 4` directly is always safe. `./rpgl diagnose` returns **2** when script inspection failed/partial.
- **`python3 -m rpglaunch.win_preflight <paths...>`:**
  - Requires host `ruby` on `PATH` (`MRI`, using `RubyVM::AbstractSyntaxTree`).
  - Calls `sections(path)` on loose `.rxdata`/`.rvdata`/`.rvdata2` files and runs `RPGLaunchCompat.inspect_pack` on them in memory with stub `Audio` and `Graphics` and `ENV` defaults (`RPGL_FMOD_FALLBACK=1`, `RPGL_LINKER=auto`, `RPGL_ZEUS=1`, `RPGL_RULES` removed). It **never runs `eval` on game text** — it only parses remaining sections with `RubyVM::AbstractSyntaxTree.parse` and inspects call nodes.
  - Verdict labels per remaining `Win32API.new` (or all `Win32API.new` if section unchanged): `TROCADO` (heuristic: preload simulation changed the section and that line no longer shows `Win32API` at that byte column), `ACEITO (shim)` (`fn` in `SAFE[base]`), `CONDICIONAL (mouse)` (`GetCursorPos`/`ScreenToClient` on `user32` — depends on config; also flags partial), `DINÂMICO` (non-literal args; partial), `RECUSADO (padrão)` (`base` in `SYSTEM` and not accepted; **sets exit code 2 after release prep**), `AVISO (DLL externa)` (DLL not in `SYSTEM`; also flags partial even if some native wrapper could handle it).
  - Exit code `0` only when every scanned pack read cleanly with no `\ufffd` and all reported calls were `ACEITO` or `TROCADO`. Exit code `2` otherwise, including packs inside `.rgssad` (which it refuses to open: `pacote não aberto`).
  - Note on walking a folder: `targets()` yields both `Scripts.rxdata`/`rvdata`/`rvdata2` and `game.rgssad`/`rgss2a`/`rgss3a` files it finds (any name case). If you pass an unpacked project folder that still contains `Game.rgssad` alongside extracted scripts, `Game.rgssad` is checked too and triggers `PARCIAL`/exit `2`. Passing the extracted `Scripts.rxdata` **file path directly** avoids that.
  - Simulates default config only (not your `profiles` or custom `mkxp.linker`/`mouse` settings), and has no reachability analysis (lists calls inside methods that may never run). Exit `0` never guarantees the game boots; exit `2` is a review list, not a verdict that the game crashes.
- **`python3 -m rpglaunch.ruby_scan /path/Scripts.rxdata`:** uses `ruby` (`Ripper` + `JSON` in `ruby_scan.rb`, `--ruby` selects binary, `--rgss-only` limits to Win32/RGSS categories). Reports `AUSENTE`, `POSSÍVEL`, `AVISO`, `PARCIAL` and exits `2` if `PARCIAL` occurs (or read fails). Does not resolve `send`/aliases/`eval` or event-script Ruby.
- **`python3 -m rpglaunch.loop_audit /path/to/Audio --expected expected.json`:** requires `mutagen` (`python3-mutagen`). `expected.json` must be an object mapping relative paths from the `Audio` root (with extension, forward slashes, e.g. `"BGM/song.ogg": [22050, 44100]`) to **two positive integers** `[start_frames, length_frames]` (the checker rejects zero/negative values, duplicates in JSON keys and lengths pushing past estimated frames). Prints JSONL per `.ogg`/`.oga` (no symlink follow) with tags, sample rate, channels, estimated frames and `status`/`matches`. It is strict about tags being present exactly once, digits-only and fitting duration. **It exits 0 after printing rows even when entries are missing or do not match — inspect the JSONL statuses.**

## Static analysis vs. real runtime on packed games

On a packed RMXP game such as `Final Fantasy Friendship v0.2` (`Game.rgssad` present, `Data/Scripts.rxdata` absent on disk):

- `./rpgl diagnose "$G"` finds `Game.rgssad` (prints `Recurso nativo ou pacote (não aberto)`), prints `Game.ini` (`Library`, `Scripts`, `RTP*`), mkxp options and loose audio codec findings, then prints `Inspeção parcial` because `Data/Scripts.rxdata` is not on disk and exits `2`. It also prints `Pacotes não são inspecionados; o preload usa as seções do runtime.` — this is expected and accurate.
- Running the game via `./rpgl run "$G"` (with mkxp-z) still loads the pack's scripts **in memory inside mkxp-z**, where `preloadScript` runs. That is why the real game works after fixing the FMOD section recognition while offline script inspection still cannot see it.
- `./rpgl run` targets: `./rpgl run "$G"` (folder path) always works regardless of `pretty_name` or index contents; `./rpgl run <gid>` works only while that game is in `library.json`.

## Messages that are not fatal errors

- `Recurso nativo ou pacote (não aberto)` and `Inspeção parcial` from `diagnose` on a packed game: offline inspection limit, not a launch failure.
- `risco de incompatibilidade de codec/extensão/canais` on `adpcm_ms` WAVs: audio codec warning, independent from `LoadLibrary` failures. Test with `audio-check` or per-game `audio.force` only if you actually hear missing effects.
- `InitializeSandbox() called with multiple threads in process gpu-process`: NW.js warning, generally harmless.
- `MESA-EGL` warnings under Wine: not necessarily fatal.
- `mkxp-z busy: close the other game first` in the log: another supervised mkxp-z game is holding `mkxp.lock` (or a stale process is still running). Close it first.
- Exit code `130`: process interrupted with Ctrl+C.
