# RPGLaunch

## Noctis · Órbita

A interface Qt combina abas de coleção, filtro de engine e palco do jogo. Veja [o guia](docs/ATLAS.md) e [o mapa de opções](docs/OPCOES.md). Sem dependências adicionais ou migração de arquivos.

## Experimental in-game tools

F6 toggles a hidden toolbar, Insert changes mode, Delete switches focus in floating mode, F10 opens cheats, F7 cycles speed and F8 holds turbo (mkxp-z and standard NW projects). Opt in via Ctrl+K → Cheats. Back up first. Use the arrows and Enter to navigate native windows. Double-tap an arrow to auto-scroll. EasyRPG uses native controls (Properties → EasyRPG controls). See [engine support and limitations](docs/CHEATS.md).

## Noctis desktop (unreleased)

Run `./rpgl gui` with PySide6. Use Ctrl+K for commands, Ctrl+, for settings, F1 to inspect current bindings. Ctrl+1/2 toggles grid/list, Ctrl+3 toggles the inspector. Use Settings → Shortcuts to change bindings. See [Noctis](docs/ATLAS.md) for profiles, removal, recovery and offscreen checks. Tk remains a reduced fallback.

RPGLaunch is a Linux launcher for RPG Maker games (2000, 2003, XP, VX, VX Ace, MV, MZ). It detects the engine, chooses a native runner first, prepares runtime and audio settings, and lets you override the runner per game.

The version number lives in `rpglaunch/__init__.py` (`__version__`), and tagged releases are on [GitHub Releases](https://github.com/RyanHPC/rpglaunch/releases). Check the local code version with:

    python3 -c 'import rpglaunch; print(rpglaunch.__version__)'

RPGLaunch does not bundle RPG Maker runtimes, RTP data or games.

## Supported engines

| Engine | Default runner | Real-game status |
|---|---|---|
| RPG Maker 2000 | EasyRPG Player | Tested with a real RM2000 game (system EasyRPG). Optional Flatpak backend needs per-game audio verification. |
| RPG Maker 2003 | EasyRPG Player | No real RM2003 game tested yet. |
| RPG Maker XP | mkxp-z 2.4.0 | 1 real game opens and runs on mkxp-z: `Final Fantasy Friendship v0.2` (FMOD Ex 1.5 replaced in memory by RGSS `Audio`). Full campaign, saves and loop-point equivalence are not exhaustively audited. |
| RPG Maker VX | mkxp-z 2.4.0 | No real VX game tested yet. |
| RPG Maker VX Ace | mkxp-z 2.4.0 | Tested; one game prefers Wine (saved override). |
| RPG Maker MV | Dedicated NW.js 0.29.4 | Tested with an MV 1.6.1 game. |
| RPG Maker MZ | NW.js (managed copy in `runners/nwjs` or system `nw`) | Tested with a real game. |

"Tested" entries mean a real game was opened through the launcher on the maintainer's machine. They are not claims about every game on an engine, and synthetic unit tests alone are never counted as real-game tests. See `docs/COMPATIBILITY.md` for details.

## Runner policy

- RM2000/2003: EasyRPG Player (`easyrpg.backend` is `"auto"` by default: native `easyrpg-player` first, then Flatpak `org.easyrpg.player` when installed). Even with `.avi` videos present, EasyRPG is preferred by default. Wine is a manual override.
- XP, VX, VX Ace: mkxp-z. Wine only when mkxp-z is missing or when selected as an override/fallback choice.
- MV: dedicated NW.js 0.29.4 (`0.29.4` by default). The dedicated MV runner does **not** fall back to a system `nw` on `PATH`, because NW.js 0.120.0 aborted on the tested MV 1.6.1 game (a manual `runner_paths.nwjs_mv` path can point to another binary explicitly).
- MZ: NW.js (managed runtime in `~/.local/share/rpglaunch/runners/nwjs` if present, otherwise `nw`/`nwjs` on `PATH`).
- Wine: available as a fallback when the preferred native runner is missing (controlled by `wine.enabled`, default `true`) and as a per-game manual override.
- **Wine is never tried automatically after a game fails.** On mkxp-z errors, the launcher only logs hints after the process exits (for example suggesting `diagnose` or a manual `run ... --runner wine` if the missing dependency is essential).

## Requirements

Core:

- Linux with **Python 3.11+** (standard library for the CLI and config).
- One of the runtimes for each engine you want to play: EasyRPG Player (native package and/or Flatpak `org.easyrpg.player`), mkxp-z 2.4.0, NW.js 0.29.4 for MV, NW.js for MZ, and Wine for Wine runs.

Recommended / feature-specific packages:

- **PySide6** for the Qt GUI; **Tkinter** (`tk`) as fallback. GUI runs games in a supervised thread, so the same mkxp-z single-session lock applies.
- **ffmpeg** and **ffprobe**: used for audio inspection (`audio-check`, `diagnose`), audio conversion (`audio.convert`, default `true`) and tracker-music rendering (`.it`, `.xm`, etc.).
- **SoundFont (`.sf2`)** and **FluidSynth support** for MIDI in mkxp-z/EasyRPG when available. On Arch: `fluidsynth` and `soundfont-fluid`. Note that a SoundFont only affects MIDI, not WAV/Ogg playback.
- **Host `ruby` (MRI 3.x recommended for preflight)**: needed by the Ruby preload unit tests, `python3 -m rpglaunch.ruby_scan` (uses `Ripper` and `JSON` via `ruby`) and `python3 -m rpglaunch.win_preflight` (uses `RubyVM::AbstractSyntaxTree` in MRI). mkxp-z embeds its own Ruby; the preload logs `RUBY_DESCRIPTION` (`[rpgl] runtime: ...`) so you can see the actual embedded runtime, which is **not** proven by `ruby -v` on the host.
- Optional: **`python3-mutagen` / `mutagen`** for the Ogg Vorbis loop-tag audit (`loop_audit.py` and its real-tag test); **`flatpak`** if you want the Flatpak EasyRPG backend.

### Notes on installation

`./install.sh` targets **Arch / Garuda** (`pacman`, and `paru` or `yay` from AUR). It installs core packages and tells you how to get mkxp-z, because mkxp-z has no official Arch package. It currently does **not** install host `ruby`, `python-mutagen` or `flatpak`. To install those extras on Arch:

    sudo pacman -S --needed ruby python-mutagen flatpak

For EasyRPG Flatpak (`org.easyrpg.player`), add Flathub and install it if you want to use `easyrpg.backend` set to `"flatpak"` (or let `"auto"` use it when native EasyRPG is absent):

    flatpak remote-add --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
    flatpak install flathub org.easyrpg.player

Details and caveats of the Flatpak sandbox (in Portuguese): `docs/EASYRPG_FLATPAK.md`. Real-game audio inside Flatpak is **not** proven by its synthetic tests yet.

## Installation and first run

    ./install.sh          # Arch/Garuda dependencies; compiles nothing
    ./rpgl doctor         # check runners, ffmpeg/ffprobe and RTP paths
    ./rpgl doctor --net   # download only missing managed runtimes (mkxp-z / NW.js)

**About `doctor --net` and mkxp-z:**

- Downloads go to `~/.local/share/rpglaunch/runners/` and are only attempted with `--net`.
- The mkxp-z download URLs in `rpglaunch/config.py` (`MKXPZ_URLS`) come from the Kawariki project and are marked in the source as **not verified**. If they fail or you prefer your own build, install/unpack mkxp-z 2.4.0 manually (dedicated folder, writable directory, not a symlinked `mkxp.json`) and either point `"mkxpz"` in `runner_paths` in `~/.config/rpglaunch/config.json` to its executable, or place it where `rpglaunch/provision.py` looks (e.g. `~/.local/share/rpglaunch/runners/mkxpz.AppImage` or a folder under `runners/`). The `install.sh` message also mentions an AppImage build from a third-party release page; use whichever build you trust.

**Where games are scanned from:**

By default `library_paths` in `~/.config/rpglaunch/config.json` is `~/Games/RPG`. Edit that list to add your own game folders, or use **Add folder** in the GUI and then **Scan**.

XDG locations (all respect `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`):

- Config: `~/.config/rpglaunch/config.json`
- Library index: `~/.local/share/rpglaunch/library.json`
- Managed runners, Wine prefix, RTP: `~/.local/share/rpglaunch/{runners,wineprefix,rtp}`
- Log: `~/.local/state/rpglaunch/rpglaunch.log`
- Cache (converted audio, temporary session folders, covers, MV fontconfig): `~/.cache/rpglaunch/`

## Usage

Scans retain previously indexed games even if offline or removed. No automatic pruning.
`./rpgl diagnose PATH` and `./rpgl audio-check PATH` report possible Japanese
asset basename conversions. On EasyRPG, CP437-misdecoded CP932 basenames get
temporary alias symlinks by default (the GUI cannot pass a flag); originals are
never renamed. Disable with `"easyrpg": {"fix_asset_names": false}`; the
`--fix-asset-names` flag of `./rpgl run` forces it on. Raw CP932, EUC-JP and
other alternative routes are diagnostic only. Existing stems win. Detection is
heuristic; directories and packed assets are not repaired.

### Library and running games

    ./rpgl scan
    ./rpgl list
    ./rpgl list --json
    ./rpgl detect /path/to/game

    # Run by folder path (works even when the game is NOT in the index or library_paths):
    ./rpgl run /path/to/game
    ./rpgl run /path/to/game --dry-run

    # Run by indexed id or name:
    ./rpgl run <gid-or-name-from-list>

Temporary runner choice for one launch only (does not change saved preference):

    ./rpgl run /path/to/game --runner mkxpz
    ./rpgl run /path/to/game --runner easyrpg
    ./rpgl run /path/to/game --runner wine

Permanent override for a game **already in the index** (`./rpgl list`):

    ./rpgl set-runner <indexed-game> wine
    ./rpgl clear-runner <indexed-game>

`list` marks saved overrides as `override=...`; `list --json` includes `runner_override`.

Graphical interface:

    ./rpgl gui

**Why `game not found` can happen even with the right window title:**

- `./rpgl run "Some Name"` looks **only in the library index** unless `"Some Name"` is an existing directory path on disk. Use `./rpgl run "/full/path/to/folder"` for a game you have not indexed or whose folder is outside `library_paths`.
- Indexed names come from the **folder name** (`library.pretty_name`), not from `Title=` in `Game.ini`: underscores and **dots** are replaced with spaces. A folder `Final Fantasy Friendship v0.2` becomes indexed name `Final Fantasy Friendship v0 2`. Run `./rpgl list` to see exact names and `gid`s.
- Known issue in this version: a game added to `library.json` by running `/path/to/game` **outside** `library_paths` is dropped from the index by a later `./rpgl scan` (or GUI scan), because `library.merge` currently returns only the newly scanned list. Running it by full path keeps working.

### RGSS / mkxp-z diagnostics (does not start the game)

    ./rpgl audio-check /path/to/game
    ./rpgl audio-check /path/to/game --runner mkxpz
    ./rpgl diagnose /path/to/game
    ./rpgl diagnose /path/to/game --show 0

- `audio-check` inspects loose audio files (`Audio/`, `www/audio/`, etc.) for format/codec/case/extension risks and RTP/folder notes for the selected runner. It does **not** convert files and does **not** execute the game.
- `diagnose` prints the selected runner settings (`mkxp` profile), `Game.ini` fields, names of native `.dll` and `.rgssad`/`.rgss2a`/`.rgss3a` files found (it does **not** open those archives), fonts filenames, and — **if `Data/Scripts.*` exists as a loose file** — lists sections and suspicious lines via `script_pack.py`, plus runs the same audio inspection. `--show 0` prints all lines of section index `0` (change the number to the section index shown in the report).
- `./rpgl diagnose` and `./rpgl audio-check` accept an absolute folder path even when the game is not indexed. `diagnose` exits with code **2** when inspection is partial (for example, scripts only inside `Game.rgssad`).

## mkxp-z, Win32API, Ruby shims and FMOD

### How the preload is activated

`runners.py` writes `mkxp.json` pointing `preloadScript` to `rpglaunch/vxace_compat.rb` (and `rpglaunch/audio_map.rb` when an audio overlay is active). The preload is enabled when `mkxp.win32_compat` is `true` (default `true`) **and** either:

- the game is VX Ace, or
- the game is XP/VX and `mkxp.legacy_rgss` is `true` (default `true` in `config.py`).

`mkxp.win32_compat: false` disables the preload on all three; `mkxp.legacy_rgss: false` disables it on XP and VX only.

**Originals are not touched:** `Scripts.rxdata` / `Scripts.rvdata` / `Scripts.rvdata2` and packed `.rgssad` files on disk are never edited by the preload. mkxp-z unpacks scripts in memory first; the preload modifies the in-memory `$RGSS_SCRIPTS` strings.

### What the preload does in memory

- **Ruby 1.8-era shims** (only defined if missing; existing public, protected or private methods are left alone; each logs `[rpgl] Ruby shim: ...` once per process when first used): `Array#nitems`, `Array#choice`, `Hash#index`, `Object#type`, `File.exists?`, `Dir.exists?`.
- **Restricted Win32API**: a `Factory` wraps `Win32API.new` (`call`/`Call` on the object). Matched case-insensitively with `.dll` optional:
  - `user32`: `GetAsyncKeyState`, `GetKeyState`, `GetKeyboardState` (fills mutable 256-byte buffers and reports frozen buffers in the log instead of crashing with `FrozenError`), `GetSystemMetrics` (screen sizes when the binding exposes them), `GetClientRect`, `FindWindow`, `FindWindowA`.
  - `kernel32`: `GetTickCount`.
  - `winmm`: `timeGetTime`.
  - Optional mouse (opt-in): `"mouse": "client"` in the `mkxp` settings (off by default) enables `GetCursorPos` / `ScreenToClient` approximations using `Input.mouse_x`/`Input.mouse_y`.
  - Other Win32 functions in Windows system DLLs (`kernel32`, `user32`, `gdi32`, `winmm`, `shell32`, `advapi32`, `ole32`, etc.) are **refused** with a clear `Failed loading <dll>!<fn> ...` error instead of loading a DLL — e.g. `LoadLibrary`, `mciSendString`, registry APIs, `ReadProcessMemory` and INI file reads outside the recognized RGSS Linker group. Non-system DLLs are not blanket-blocked by name, but they still have to work on Linux (usually they fail in `Win32API.new`).
- **Zeus fullscreen** (`mkxp.zeus`, default `true`): only a specific recognized pattern is replaced in memory by `Graphics.fullscreen`/`Graphics.scale` helpers (`F5` toggles fullscreen, `F6` toggles ratio in windowed mode).

### FMOD → native RGSS `Audio` (`mkxp.fmod_fallback`, default `true`)

The launcher prefers mkxp-z's native RGSS `Audio` over loading `fmodex.dll` on Linux. Three shapes are handled in memory when fallback is enabled and `Audio.bgm_play` exists:

1. **RGSS Linker + FMOD Ex groups** (`RGSS Linker` + `Init_FmodEx` wrapper sections, e.g. Fiora-style packs): matched as a group and replaced together (`mkxp.linker` defaults to `"auto"`; you can also supply an explicit list of section indices in `mkxp.linker` for a specific layout).
2. **FMOD Ex Library sections** (`fmodex.dll` + `LoadLibrary` + `System_Create`, e.g. `FModEx Library`, or another name when matched by `plan_audio`) plus separate `FMOD Ex Audio` / `Audio (Fmodex)` Audio-module wrappers.
3. **Extra module-aware attempt (`plan_audio`)** for non-standard layouts, trying to replace recognized FMOD modules (`FModEx`, `FMod`, `Audio` wrappers) while preserving unrelated classes in the section and keeping line count, and refusing if FMOD dependencies remain. Classic section names/signatures still use the well-tested section replacement path first when they qualify.

**What happens when replaced:** FMOD scripts are emptied (or reduced to the position shim). If remaining game scripts reference `FMod.bgm_position` / `FMod.bgs_position`, the preload installs a tiny `FMod` module whose position methods call `Audio.bgm_pos` / `Audio.bgs_pos` (returning `0.0` on error).

**Why Hiretsukan FMOD Ex 1.5 works now (regression fixed after 33ee715):**

Commit `33ee715` introduced a stricter `mixed?` check that refused any `File.open`. The classic `FMOD Ex 1.5` script (Hiretsukan / Kevin Gadd; three modules `FModEx`, `FMod`, `Audio` in one section) reads `Audio/BGM/Looptimes.txt` with `File.open(..., "r")` around line 808, so the library was refused and then crashed on `LoadLibrary`. Current code (`3bd9b28`) allows **simple literal read-only calls** matching `File.open(arg, "r")` or `"rb"` (single quotes also allowed, no nested parentheses on the same simple argument pattern).

Still refused by the classic section guard: write modes (`"w"`, `"a"`, `"r+"`), `File.open` without a literal read mode, `File.write` / `File.delete`, `Game_`/`Scene_`/`DataManager` references, `rgss_main`, `require`, `eval`, other top-level modules, etc. When a matching FMOD library is refused on this guard, the log includes `FMOD não substituído: seção mista (...)` with the trigger snippet. Refusal logs by section index and name also appear earlier in the preload log.

**FMOD limits you must know:**

- This uses RGSS `Audio`, **not** the FMOD API: FMOD effects/DSP, custom channels and FMOD file types not supported by the native decoder are not emulated. Scripts calling extra `FMod`/`FModEx` functions elsewhere can still fail — then Wine (`--runner wine`) is the fallback choice.
- **`LOOP_TABLE` and loop points are not loop playback positions.** If `LOOP_TABLE` assignments are detected in replaced code, they are reported in the log as discarded with tags not verified; the numbers are not converted. `Audio.bgm_pos` reports position (seconds in mkxp-z), not a loop point. mkxp-z repeats Vorbis streams from `LOOPSTART`/`LOOPLENGTH` Ogg comments under specific rules (see `docs/audio-compat.md`, in Portuguese).
- Scripts starting with global guards like `unless $FMODEX` wrap their modules inside an `if`/`unless` AST node rather than top-level `module` nodes, so the module-only path does not strip them; the classic named/signature path handles the layouts it recognizes. Complex `Game_System` extensions outside replaced FMOD code and unusual Win32 calls can still need Wine.

### Per-game profiles in `config.json`

You do not need to change global settings for one trouble game. Add entries under `profiles` keyed by the game's 12-character `gid` (shown by `./rpgl list`). `profiles.py` merges **only** the `mkxp`, `audio` and `easyrpg` sub-dictionaries for that `gid`:

```json
{
  "profiles": {
    "0123456789ab": {
      "mkxp": {
        "fmod_fallback": false,
        "font_sub": ["Arial>Liberation Sans"]
      },
      "audio": {
        "force": ["Audio/SE/007.wav", "Audio/SE/026.wav"]
      },
      "easyrpg": {
        "backend": "system"
      }
    }
  }
}
```

- `fmod_fallback: false` for a `gid` disables FMOD replacement for that game (useful to compare or to choose Wine behavior intentionally).
- `audio.force` is a list of exact relative paths (like `Audio/SE/007.wav`) to force into audio conversion preparation; top-level `audio.force` applies to every game with that relative path, whereas `profiles.<gid>.audio.force` scopes it to that `gid` only. Conversion goes to cache and does not overwrite source audio. Conversion does not preserve Ogg loop comments.
- `mkxp.font_sub` (e.g. `["Arial>Liberation Sans"]`) uses fonts mkxp-z can find in `Fonts/` or RTP; it does not install Windows fonts.

Other `mkxp` settings from defaults: `fullscreen` (`false`), `win_resizable` (`true`), `fixed_aspect_ratio` (`true`), `smooth_scaling` (`false`), `force_egl` (`true` — sets `SDL_VIDEO_X11_FORCE_EGL=1`, needed on the maintainer's XWayland+NVIDIA setup because GLX context creation failed), `appdata` (`false` — sets `APPDATA` to `~/.local/share/rpglaunch/appdata/` when `true`, without migrating saves or expanding `%APPDATA%` literals in Ruby strings).

## What is written on disk (and what is not)

- **Game scripts and script archives:** never modified on disk. Preload edits happen only on strings in RAM.
- **Audio files:** original audio files are not overwritten. Converted WAVs go to `~/.cache/rpglaunch/audio/v1/` (invalidated by path, size and timestamps); temporary per-run project/overlay folders live in `~/.cache/rpglaunch/session-*` and are cleaned up in the launcher's `finally` block on normal/supervised exits (killing with SIGKILL may leave cache/temp folders behind).
- **`mkxp.json`:** written next to the **mkxp-z binary** (not in the game folder) for runs, and temporarily backed up and restored when the mkxp-z session ends. A previous `mkxp.json` in that folder is treated as managed state. If `mkxp.json` is a symlink, the launcher refuses and asks for a dedicated mkxp-z directory. `--dry-run` does not write it.
- **Only one supervised mkxp-z session at a time:** the launcher holds `~/.local/state/rpglaunch/mkxp.lock` and refuses to start a second mkxp-z game while the first one is still running (`mkxp-z busy`). The GUI also runs mkxp-z supervised.
- **Video preservation:** Wine runs use unchanged videos; legacy codecs may not play. `./rpgl movies PATH` only checks temporary transcodes. `--restore` is disabled; old backups are not moved. `movies.normalize` controls the manual check only.
- **Casefix for NW.js (`casefix.nwjs`, default `true`):** for `nwjs` and `nwjs_mv` runs (not mkxp-z or Wine), creates lowercase symlinks inside asset directories (`img`, `audio`, `data`, `fonts`, `movies`, `js`, also under `www`) pointing to the original mixed-case files, and records them in `<game>/.rpgl/links.rpgl-case`. It does not rename your original files. (The `casefix.rgss` key exists in defaults but is not applied by `launcher.py` in this version.)
- **Saves:** games save normally (mkxp-z `gameFolder` and EasyRPG `--save-path` point to the real game directory; Wine uses the prefix). Back up saves before testing a game for the first time.

## Offline read-only script tools

All of these read files without executing the game's Ruby code and without modifying the input files:

| Command | What it reads | Exit codes |
|---|---|---|
| `python3 rpglaunch/script_pack.py /path/Data/Scripts.rxdata --show 0` | Loose Marshal 4.8 script files (`.rxdata`, `.rvdata`, `.rvdata2`) with limits (32 MiB file, 4 MiB per uncompressed section, 64 MiB total) | `1` on `ValueError`/`OSError`, `0` otherwise |
| `python3 -m rpglaunch.win_preflight /path/Scripts.rxdata` | Loose `Scripts.*` files only. Simulates `inspect_pack` in host MRI Ruby 3.x and lists remaining `Win32API.new` calls via AST | `0` when all found literal calls are `ACEITO (shim)` or `TROCADO`; `2` if any is `RECUSADO`, `CONDICIONAL`, `DINÂMICO`, `AVISO`, `PARCIAL`, has encoding replacement (`U+FFFD`), or a file/pack cannot be read |
| `python3 -m rpglaunch.ruby_scan /path/Data/Scripts.rxdata` (`--rgss-only` optional, `--ruby /path/ruby` optional) | Loose `Scripts.*` via `script_pack.py`, analyzed with `Ripper` in Ruby (`ruby_scan.rb`) | `2` when there are `PARCIAL` findings or incomplete read, else `0` |
| `python3 -m rpglaunch.loop_audit /path/to/Audio --expected expected.json` (`--scripts /path/Scripts.rxdata` optional) | Loose `.ogg`/`.oga` Vorbis tags (`LOOPSTART`, `LOOPLENGTH`) using `mutagen`; JSONL on stdout | Needs `mutagen` (prints error otherwise). **Always check the JSONL `status` fields: exit code 0 does not mean tags match** |

Details on `win_preflight`:

- Accepts one or more paths (loose `Scripts.rxdata`/`rvdata`/`rvdata2` files or folders to walk recursively). Passing a single extracted file like `.../Scripts.rxdata` directly is cleanest.
- Labels mean: `TROCADO` (the preload simulation removed/replaced code on that line — heuristic based on remaining text), `ACEITO (shim)` (in `SAFE`), `RECUSADO (padrão)` (system DLL not in `SAFE`, would raise in default policy), `CONDICIONAL (mouse)` (`GetCursorPos`/`ScreenToClient`, depends on mouse config), `DINÂMICO` (non-literal DLL/function args), `AVISO (DLL externa)` (non-system DLL), `PARCIAL` (parse failure or unreadable input).
- It lists `Win32API.new` literals **even inside methods the game may never call** (no reachability analysis), and simulates the default profile (`fmod_fallback=1`, Zeus on, Linker `auto`), **ignoring your personal `profiles` and `mkxp` options** in `config.json`.
- It never evaluates game script text. (Ruby unit tests for the preload only `eval` the launcher's own static `FMOD_POSITIONS` helper string.)

### `.rgssad` / `.rgss2a` / `.rgss3a` are not opened by offline tools

`script_pack.py`, `ruby_scan`, `win_preflight` and the script section part of `./rpgl diagnose` read **only loose `Data/Scripts.*` files** in this release. If a game keeps its scripts inside `Game.rgssad` (like many encrypted/packed RMXP games), `./rpgl diagnose` reports partial script inspection and `win_preflight` prints `PARCIAL` and exits `2`.

This is **only an offline-inspection limitation**. At run time, mkxp-z inflates the scripts itself and the preload still runs on them in memory — that is how `Final Fantasy Friendship v0.2` works with packed scripts. For offline inspection in this release, inspect a loose `Scripts.*` file from a separate copy of the project (outside the game folder), and pass the `Scripts.rxdata` file directly to the tools above.

## Known limitations and pending work

- Packed `.rgssad` / `.rgss2a` / `.rgss3a` offline script reading is not integrated yet (planned next). A read-only local prototype was tested on synthetic packs and one real `Game.rgssad`, but it is **not** shipped in this repository yet.
- `library.merge` drops games indexed by running a path outside `library_paths` when you run `./rpgl scan` later.
- FMOD fallback uses native RGSS `Audio`, not FMOD; loop points from FMOD `LOOP_TABLE` and advanced FMOD behavior are not emulated, and unusual script mixtures can still be refused.
- Only the listed Win32API functions are emulated. Registry, MCI video playback (`mciSendString`), DLL `LoadLibrary` for arbitrary libraries, memory debugging APIs and unlisted keyboard/mouse window messages will fail when reached under mkxp-z; use `--runner wine` for games that need them.
- `doctor --net` mkxp-z URLs are Kawariki links marked unverified in `config.py`. Manual mkxp-z + `runner_paths.mkxpz` is a valid alternative.
- Language consistency: README and main status docs are in English; several code messages and three deep-dive docs (`docs/audio-compat.md`, `docs/ruby-compat.md`, `docs/EASYRPG_FLATPAK.md`) and parts of the GUI are in Portuguese.

## Running tests

    python -m unittest discover -s tests
    # or: python3 -m unittest discover -s tests

Skips depend on installed tools:

- Ruby preload/shim tests skip when `ruby` is not on `PATH`.
- The real Ogg Vorbis tag test skips unless **both** `mutagen` and `ffmpeg` are available.

Because of that, a run can end with `OK (skipped=1)` (e.g. without `mutagen`) or `OK` with zero skips when all optional dependencies exist. Historical measured results for each release are recorded in `CHANGELOG.md`. Unit tests use stubs and synthetic packs; they do not prove a real game's campaign, audio loops or saves work.

## Documentation

- `docs/COMPATIBILITY.md` — measured status per engine, runner settings, RGSS/Win32/FMOD details and troubleshooting (English).
- `docs/PROJECT_STATUS.md` — delivered vs. still pending work (English).
- `docs/ROADMAP.md` — milestones and carried-over goals (English).
- `CHANGELOG.md` — release notes and recorded test runs (English).
- `docs/audio-compat.md` (**Portuguese / em português**) — RGSS audio formats, codecs, FMOD fallback, loop points vs. positions and loop audit limits.
- `docs/ruby-compat.md` (**Portuguese / em português**) — Ruby 1.8 → 3.x compatibility matrix, shims and offline scanners.
- `docs/EASYRPG_FLATPAK.md` (**Portuguese / em português**) — EasyRPG Flatpak backend permissions and checks.

## Scope and support

This is a personal project under active development. Measurements come from one machine (Arch-based Linux, Wayland with XWayland, NVIDIA, glibc 2.44). Results on other distributions, desktop sessions or GPUs can differ. Back up your saves and test on a copy first when a game matters to you.

## License

MIT License (see `LICENSE`). RPG Maker, RTP, mkxp-z and game scripts belong to their respective owners.
