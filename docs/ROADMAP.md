# Roadmap

Version numbers here name milestones; tags on GitHub are authoritative. Goals below were checked against the source on `3bd9b28` so completed items are not listed as future work.

## v0.1.5: baseline — done (tag `v0.1.5`, `c08c7c3`)

- Runner policy for the seven supported engines, 60 unit tests at the time.
- First real-game checks (RM2000 on EasyRPG, one VX Ace on Wine override, MV 1.6.1 on dedicated NW.js 0.29.4, MZ on NW.js).

## v0.1.6: CLI and runner overrides — done (tag `v0.1.6`, `1e8a753`)

- `set-runner` / `clear-runner`, saved overrides in `list`/`list --json`, improved `doctor` hints, managed downloads restricted to missing runners.
- 80 unit tests passing at that milestone.

## v0.1.7: audit fixes + engine coverage goals — tag cut early; rest carried forward

Tag `v0.1.7` was cut on `e82a8eb` for the technical audit fixes (14 fixes). The broader goals that had been listed under this milestone were only partially met before that tag; their real state is:

- Preserve manually indexed games and their overrides across later scans: **not done** (`library.merge` still returns only scanned games from `library_paths`).
- Test a real RPG Maker 2003 game: **not done**.
- Test a real RPG Maker XP game: **done during the v0.1.8 cycle** (1 game, `Final Fantasy Friendship v0.2`, on mkxp-z with FMOD fallback; scope limits noted in `PROJECT_STATUS.md`).
- Test a real RPG Maker VX game: **not done**.

## v0.1.8: RGSS/mkxp-z and Win32 compatibility — included in this release

- mkxp-z on XP, VX and VX Ace with `vxace_compat.rb` preload (`win32_compat` and `legacy_rgss` defaults on), Ruby shims, restricted Win32API and Zeus handling.
- FMOD fallback to native `Audio` (RGSS Linker, FMOD Ex Audio wrappers, standalone FModEx and module-aware attempt, `FMod` position bridge) and fix for `File.open(..., "r")` of Hiretsukan FMOD Ex 1.5.
- Offline inspection on loose script packs (`script_pack.py`, `./rpgl diagnose`, `./rpgl audio-check`, `ruby_scan`, `win_preflight` with fixed exit codes for `RECUSADO`, `loop_audit`) plus per-game `profiles` overrides in `config.json`.
- Audio preparation/caching/SoundFont handling and EasyRPG Flatpak backend on `main` after the `v0.1.7` tag.
- Updated README/status/compatibility docs, `CHANGELOG.md`, `.gitignore` protection for game script data and `__version__` bumped to `0.1.8`.

## v0.1.9: packed archives, library index integrity and real-game coverage

- **Integrate a read-only `.rgssad` reader** (starting from review of the maintainer's tested prototype, not blindly copying it):
  - Pure-Python format parsing (no game code or native Windows DLL execution); never write inside the game directory and never touch saves.
  - Strict entry-count, compressed/uncompressed size and path validation; refuse symlinks/path traversal (`..`, absolute paths, backslash tricks); refuse ambiguous duplicate script entries.
  - Make `script_pack.py` able to yield scripts from either loose `Scripts.*` or an archive selected explicitly/read-only, or expose `--from-rgssad` (decide one clean API, then wire `diagnose`, `ruby_scan` and `win_preflight` to it).
  - Keep streaming/in-memory processing as default so scripts are not extracted into game folders; any `--out` option must require a destination outside the game root.
  - Tests with synthetic v1 (and v3 where feasible for RGSS formats tested) packs including truncated/corrupt headers, bad keys, oversized entries and traversal names. Commit **no** proprietary game scripts.
- **Fix `library.merge`** so games indexed from outside `library_paths` (via `run <path>`) and their `runner_override` survive `./rpgl scan` and GUI rescans; add regression tests.
- Test at least one real RPG Maker **VX** game and one real RPG Maker **2003** game through the launcher and record measured results.
- Verify EasyRPG Flatpak with real games (audio formats, SoundFont/MIDI, save/load in slot, RTP visibility) and update `EASYRPG_FLATPAK.md` scope.
- Check and document trusted mkxp-z download sources (or checksums) for `doctor --net`; update `install.sh` or docs so `ruby` and optional `mutagen` are clear to test contributors.
- Investigate remaining FMOD patterns only with evidence (global `$FMODEX` guards, extra `Audio` hooks, custom loop files) without weakening the write/eval safety guards.

## v0.2.0: first public candidate (still future)

- Complete installation guide for distributions other than Arch/Garuda (currently tested mainly on Arch).
- Reliable, verified `doctor --net` downloads (or clearly verified manual steps) and consistent RTP discovery docs.
- Full GUI workflow with consistent language (decide English vs Portuguese policy for UI/messages/docs and apply it).
- Compatibility matrix backed by recorded real-game runs across all seven engines where possible.
- Automated CI or a documented reproducible test matrix (including Ruby + `mutagen` so skips are explicit, and a check that no hidden/bidi Unicode lands in source diffs).
