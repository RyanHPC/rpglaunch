# Cutscenes in RPG Maker 2000/2003 games

## The problem

EasyRPG Player has no movie decoder. Checked against upstream (EasyRPG/Player `master`, 0.8.1.1 release, issue #1036 and the Ghabry fork commit `37edc37`): the "Play Movie" event command only prints

    Warning: Couldn't play movie: <name>. Movie playback is not implemented (yet).

and the game continues. That fork commit moves the command into the base interpreter and adds an `#ifdef HAVE_FFMPEG` branch, but contains no decoder. No release, Flatpak or CI build plays movies, so there is nothing to download.

## What RPGLaunch does

1. **Detection.** `./rpgl doctor` and `./rpgl video status` report the Player version, whether the binary links FFmpeg, whether it still contains the "not implemented" text, and which external player is available. The same facts are written to the launcher log at every launch of a game that has videos.
2. **Movie bridge (default).** For RM2000/2003 games with videos run through a supervised EasyRPG session, the launcher reads the Player output. When the Play Movie warning appears it:
   - looks the file up in the game's `Movie` folder, ignoring case, extension and any folder part (read-only; the game folder is never written);
   - freezes the Player process tree (`SIGSTOP`), so the game, its timers and its music wait exactly where the command ran;
   - plays the file fullscreen with `mpv` (or `ffplay`), with sound, at `video.volume`;
   - resumes the Player (`SIGCONT`) and, under Hyprland, asks the compositor to focus the game window again.

   Esc, Enter or `q` skip the video (mpv); Space pauses it. Any failure (file missing, player missing or crashing, timeout) is logged, the game is resumed at once and behaves as before: the cutscene is skipped.
3. **Native Player slot (optional).** If you have an EasyRPG Player build that decodes video, put it under `~/.local/share/rpglaunch/runners/easyrpg-video/` (or let `./rpgl doctor --net` install one, see below). It is used for RM2000/2003 games that have videos, only when detection finds FFmpeg linked and no "not implemented" text. A build with a stored manifest is re-checked by SHA-256 at every launch; a mismatch disables it. When it is in use the bridge is switched off.

## Requirements

- `mpv` (preferred) or `ffplay` from `ffmpeg`: `sudo pacman -S mpv`. Both play Indeo, Cinepak, DivX/XviD, MPEG-1/4, WMV and similar legacy codecs through libavcodec. Nothing is converted, so no converted files are created.
- A supervised launch (the normal GUI and `./rpgl run`). Detached launches cannot be watched.

## Configuration

Keys live under `video` in `config.json` (see [options](OPTIONS.md)); they are not in the settings window.

| Key | Default | Meaning |
| --- | --- | --- |
| `bridge` | `true` | `false` restores the old behaviour (videos skipped) |
| `player` | `auto` | `auto`, `mpv` or `ffplay` |
| `player_path` | empty | explicit player executable |
| `pause_game` | `stop` | `stop` freezes the game; `none` lets it run behind the video |
| `fullscreen` | `true` | fullscreen or normal window |
| `volume` | `100` | 0-100 |
| `allow_skip` | `true` | Esc/Enter/q skip (mpv only; ffplay always allows Esc/q) |
| `refocus` | `true` | refocus the game after the video (Hyprland, via `hyprctl`) |
| `timeout` | `7200` | seconds before a stuck player is killed |
| `use_managed` | `true` | use the managed native Player when present |
| `managed` | see below | optional verified download |

### Optional verified download of a native Player

Nothing is downloaded unless you fill all three fields, and only `./rpgl doctor --net` triggers it:

```json
"video": {"managed": {"url": "https://example.org/easyrpg-player-video.tar.gz",
                      "sha256": "<64 hex digits of that archive>",
                      "accepted": true}}
```

The URL must be https, the archive's SHA-256 must match before anything is unpacked, the archive may not contain paths or links that escape the target folder, and the unpacked Player must show video support, otherwise nothing is installed. The tool does not ship or recommend a URL: no trustworthy public build exists.

## Cache and cleanup

Only two things are written: the mpv key-binding files and downloaded archives, both under `~/.cache/rpglaunch/video`. `./rpgl video clear-cache` deletes them; add `--runner` to also remove the managed Player. Game files and saves are never touched.

## Commands

    ./rpgl doctor              # includes the cutscene section
    ./rpgl video status        # same section on its own
    ./rpgl video play FILE     # test mpv/ffplay on one video, no game needed
    ./rpgl video clear-cache [--runner]
    ./rpgl movies PATH         # existing codec check, plus a "cutscenes" summary

## Limits

- Timing is "when the Player reaches the command", not frame-exact. A few milliseconds can pass between the Player printing the warning and the freeze, and commands that follow in the same event frame have already run; they are not visible until the game resumes.
- The command's position and size arguments are not exposed by the Player output, so the video always uses the whole screen (or a normal window with `fullscreen=false`).
- The Player still shows its "Couldn't play movie" overlay line for a few seconds after the video. Version 0.8.1.1 has no switch to hide it.
- The game music stops during the video because the Player is frozen; it continues from the same point afterwards.
- Freezing a window can make some desktop environments label it "not responding". Hyprland does not. Use `pause_game: "none"` if yours does.
- If the launcher is killed with `SIGKILL` while a video plays, the frozen game stays stopped; `kill -CONT <pid>` or closing it fixes that. `SIGTERM`, `SIGHUP` and Ctrl+C resume the game first.
- With the Flatpak Player the bridge signals the whole process tree seen from the host; this has not been verified on a real Flatpak.
- AVI/MPG files that mpv itself cannot open are skipped like before.

## If the launcher dies during a cutscene

While the game is frozen, a small guard process (its own session) holds the list of frozen processes and a pipe to the launcher. If the launcher is killed (SIGKILL, crash) the pipe closes and the guard sends SIGCONT to the processes that are still the same stopped ones. If the guard cannot start, the log contains the `kill -CONT <pids>` command. A launcher stopped together with its whole cgroup (for example a terminal scope being killed) takes the guard with it; run the `kill -CONT` command by hand in that case.
