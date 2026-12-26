# Compatibility

> **Real games worked in the maintainer's tests on all seven engines.** Tested means the maintainer opened real games through RPGrimoire on their own machine. It does not mean full playthroughs, every backend, every plugin or every game. **An individual game can still fail** because its scripts, plugins or file formats differ.

Report problems in the repository's Issues with the launcher version (`./rpgrimoire --version`), engine, relevant log excerpt and, if possible, the game name. Include the runner and what happened. The default log is `~/.local/state/rpgrimoire/rpgrimoire.log`; redact private data.

| Engine | Native preference | Maintainer result |
| --- | --- | --- |
| RPG Maker 2000 | EasyRPG Player | Real game worked |
| RPG Maker 2003 | EasyRPG Player | Real game worked |
| RPG Maker XP | mkxp-z, RGSS 1 | Real game worked |
| RPG Maker VX | mkxp-z, RGSS 2 | Real game worked |
| RPG Maker VX Ace | mkxp-z, RGSS 3 | Real game worked |
| RPG Maker MV | Dedicated NW.js, then general NW.js | Real game worked |
| RPG Maker MZ | General NW.js | Real game worked |

## Choosing a runner

An available explicit choice takes priority. `--runner` on `run` is temporary. `./rpgrimoire set-runner GAME_ID wine` stores a library preference; `./rpgrimoire clear-runner GAME_ID` clears it. Use an exact ID from `./rpgrimoire list --json` to avoid ambiguous names. [Profiles](OPTIONS.md) can override library preferences. Runner identifiers are `easyrpg`, `mkxpz`, `nwjs_mv`, `nwjs` and `wine`.

Wine is a fallback when native choices are missing and `wine.enabled` is true, not an automatic retry after a crash. A required but missing EasyRPG backend can stop preparation instead. The default prefix is `~/.local/share/rpgrimoire/wineprefix`. Wine compatibility still depends on installed codecs, graphics support and the original executable.

## 2000 and 2003

Detection can be heuristic; EasyRPG handles both. Check `rtp/2000` or `rtp/2003` under the data directory. The [Flatpak guide](EASYRPG_FLATPAK.md) covers permissions. EasyRPG has no video decoder, so the launcher plays AVI/MPG cutscenes itself through an external player (mpv or ffplay) and pauses the game meanwhile; see [cutscenes](CUTSCENES.md). Without such a player the videos are skipped. With Burial, Wine DirectDraw scaling failed on the maintainer's XWayland setup. The launcher keeps original movies; `./rpgrimoire movies /path/to/game` tests conversion in temporary storage, not an installed replacement, and summarizes the cutscene bridge status.

## XP, VX and VX Ace

Managed mkxp-z URLs try 2.4.0 then 2.3.1. Other installed builds can differ. Supply missing RTP resources under `rtp/xp`, `rtp/vx` or `rtp/vxace`. A supervised session locks mkxp-z, writes `mkxp.json` next to its executable and attempts to restore any previous file on exit. A busy message means another session may hold the lock. A restore failure identifies the backup in the log.

Final Fantasy Friendship v0.2 is a recorded XP example with a Hiretsukan FMOD Ex wrapper. Successful startup with native Audio does not verify original loop timing. See [preload and Win32 limits](ruby-compat.md) and [audio diagnostics](audio-compat.md).

## MV and MZ

The managed MV default is NW.js 0.29.4 in `runners/nwjs-mv/`. Dearest Lucy (MV 1.6.1) opened with that runtime; NW.js 0.120.0 aborted in the recorded case. The general runner in `runners/nwjs/` defaults to 0.120.0 for downloads and can also resolve a system executable. MZ does not automatically select the dedicated MV runtime.

Native `.node` plugins require a compatible ABI. A plugin file listed by `diagnose` is not proof it is enabled. Check path capitalization. `casefix.nwjs` can create lowercase symlinks at launch (and refuses a game whose `.rpgrimoire` folder or registry is itself a link); `./rpgrimoire casefix /path/to/game --undo` is a separate file-changing operation, not a diagnostic.
