# Configuration reference

Use Settings for global changes and Properties for one game. The JSON file is created with defaults on first load. Close the desktop before editing it externally. Keep a copy before importing changes. Unknown keys are not a promise of runtime support. A value that fails validation falls back to its default (the rest of the file applies), and a copy of the file is kept next to it as `config.rejected-<hash>.json` so that saving settings cannot destroy it. A symbolic link to `config.json` or `library.json` is followed, not replaced.

## Default locations

| Environment root | Default RPGrimoire location | Contents |
| --- | --- | --- |
| `XDG_CONFIG_HOME` | `~/.config/rpgrimoire` | `config.json` |
| `XDG_DATA_HOME` | `~/.local/share/rpgrimoire` | `library.json`, `runners/`, `rtp/`, `wineprefix/` |
| `XDG_STATE_HOME` | `~/.local/state/rpgrimoire` | `rpgrimoire.log` |
| `XDG_CACHE_HOME` | `~/.cache/rpgrimoire` | covers, audio and session data |

## Files RPGrimoire writes

Names are relative to the folders above.

| Folder | Files |
| --- | --- |
| Config | `config.json`, `config.lock`, `config.rejected-<hash>.json`, `*.before-rename`; `symbol.png` is read if you add it |
| Data | `library.json`, `ignored.json`, `library.lock`, `library.damaged-<hash>.json`, `ignored.damaged-<hash>.json`, `*.before-rename` |
| Data | `runners/`, `rtp/`, `wineprefix/`, `save-backup-<id>-<date>-*/`, `appdata/<id>/`, `nwjs-mv/fonts.conf`, `nwjs-mv-profiles/<id>/` |
| State | `rpgrimoire.log`, `rpgrimoire.log.1` |
| Cache | `covers/`, `thumbs-v1/`, `audio/v1/`, `session-*/`, `video/`, `mkxp-games/`, `nwjs-mv-fonts/`, `rpgrimoire-speed-*` |

Deleting the cache folder while no game is running loses no settings or saves.

## Folders from the old name

RPGrimoire was called RPGLaunch. The first time it starts, the `rpglaunch` folders in the four XDG locations (settings, library, saves, runners, Wine prefix, covers and log) are renamed to `rpgrimoire`, and a link with the old name is left behind so that stored paths keep working. Paths saved in `config.json`, `library.json` and `ignored.json` are updated; the previous files are kept as `*.before-rename`. Nothing is copied or deleted (folders left empty are removed).

If the new folders already exist, only what they lack is moved. When a file in the settings or data folders differs on both sides, nothing is moved: the old folders stay in use and a warning names the files. Move the version you do not want elsewhere and start again. Identical duplicates and differing cache or log files are kept in `rpglaunch.before-rename`. If any step fails, the steps already taken are undone.

The `.rpglengine` file and the `.rpgl` link registry that may exist inside game folders are still honoured; their new names are `.rpgrimoireengine` and `.rpgrimoire`.

## Keys and defaults

The [configuration module](../src/rpgrimoire/config.py) defines types, ranges and saved values. UI labels need not match storage keys.

- `library_paths`: list of roots, initially `~/Games/RPG` expanded to an absolute path. `scan_max_depth`: 4 (0–64).
- `ui`: `language` is `en` or optional `pt-BR`. `theme` accepts `dark`, `light`, `system` or `contrast`; `accent` retains `amber` and `mint`. `density` is `normal` or `compact`. `view` accepts `grid` or `list`; `order` accepts `name`, `recent`, `plays`, `engine` or `added`. `cover_w` and `cover_h` default to 180 and 240. `maximized` and `reduce_motion` start false. `remove` defaults to `ignore`. `shortcuts` maps action names to single strokes.
- `runner_paths`: executable overrides for `easyrpg`, `mkxpz`, `nwjs`, `nwjs_mv`, `wine`, `ffmpeg`, `ffprobe`. Empty entries use discovery. `mkxpz_urls`, `nwjs_version` and `nwjs_mv_version` (release numbers such as `0.120.0`) choose which NW.js is downloaded and, when several releases are installed under `runners/nwjs*/`, which one is used; `doctor` warns when the installed release differs. A path set in `runner_paths` always wins.
- `preferred`: engine keys `rm2k`, `rm2k3`, `rmxp`, `rmvx`, `rmvxace`, `rmmv`, `rmmz`. Empty preferences leave selection automatic.
- `easyrpg`: `backend` defaults to `auto`, `encoding` to empty. `warn_formats` and `fix_asset_names` default to true. See [Flatpak paths](EASYRPG_FLATPAK.md).
- `wine`: `enabled` and `esync` start true. `prefix` defaults to the data directory's `wineprefix` (an empty value also means the default); `locale` starts empty.
- `mkxp`: `smooth_scaling`, `fullscreen` and `appdata` start false. `fixed_aspect_ratio`, `win_resizable`, `force_egl`, `win32_compat`, `legacy_rgss`, `zeus` and `fmod_fallback` start true. `font_sub` starts empty. See [Ruby compatibility](ruby-compat.md) before changing preload settings.
- `audio`: `convert` and `auto_soundfont` start true. `force` contains relative paths. `soundfont` is a separate top-level SF2 path. See [audio](audio-compat.md).
- `casefix.nwjs` defaults to true. `casefix.rgss` is a retained key, not a request to apply NW.js repairs to RGSS. `movies.min_bytes` defaults to 16384. The retained `normalize` and `keep_originals` settings do not imply movie replacement at launch.
- `video`: cutscene bridge for RM2000/2003 videos, JSON only. `bridge`, `fullscreen`, `allow_skip`, `refocus` and `use_managed` start true; `player` is `auto`; `pause_game` is `stop`; `volume` is 100; `timeout` is 7200 seconds. `managed` (`url`, `sha256`, `accepted`) is empty and nothing is downloaded unless all three are set. See [cutscenes](CUTSCENES.md).
- `cheats`: see [controls](CHEATS.md) and the [saved defaults](../src/rpgrimoire/cheats.py). Launcher shortcut names and cheat keys belong to different groups.

## Per-game overrides

Get the exact game ID from `./rpgrimoire list --json`. Merge this fragment into the existing file, replacing `GAME_ID`:

```json
{
  "profiles": {
    "GAME_ID": {
      "audio": {"convert": false},
      "cheats": {"enable_cheats": false}
    }
  }
}
```

[Profiles](../src/rpgrimoire/profiles.py) overlay `audio`, `mkxp`, `easyrpg` and `cheats`. They can set `soundfont`, `runner`, an `args` string split with shell quoting rules, and `env` as string pairs. A profile runner takes precedence over the library override, then the engine preference. An explicit empty profile runner requests automatic selection. Remove an override to inherit again. Only use trusted arguments and environment variables.

## Messages and unknown settings

- An invalid value only resets that setting. The message names it (`video.volume`), the value and the rule, and the original file is kept as `config.rejected-<hash>.json`. In lists of texts only the invalid entries are dropped. When two keys clash (shortcuts, cheat hotkeys), as few as possible are reset. In a profile only the bad setting is dropped. A file that is not a JSON object at all is not used.
- Two programs saving `config.json` (two windows, for example) keep each other's changes: only what each one changed is written, under `config.lock`. If both change the same setting, the last save wins. **Reset all** and **Import** replace the whole file, as before.
- A `config.json`, `library.json` or `ignored.json` that exists but cannot be read is never overwritten.
- Settings RPGrimoire does not know in `audio`, `easyrpg`, `movies`, `wine`, `casefix`, `runner_paths`, `video` and at the top level are reported with a suggestion (`did you mean 'scan_max_depth'?`) and ignored. Keys starting with `_`, `$` or `//` are treated as comments.
- A damaged `library.json` is copied to `library.damaged-<hash>.json` before anything can overwrite it.
- The launcher log (`~/.local/state/rpgrimoire/rpgrimoire.log`) is rotated at 5 MiB to `rpgrimoire.log.1`.
- `RPGRIMOIRE_DEBUG=1` shows Python tracebacks instead of the one-line error messages.

Exit codes: 0 success, 1 failure, 2 invalid arguments or paths, 130 interrupted (Ctrl+C), 141 output pipe closed.
