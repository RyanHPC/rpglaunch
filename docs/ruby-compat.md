# Ruby and Win32 compatibility

## Offline checks

Start with `./rpgrimoire diagnose /path/to/game`. Inspect the `Scripts` path in `Game.ini` and compare case and extracted names. Use `--show 0` for a numbered section. The restricted [Marshal reader](../src/rpgrimoire/script_pack.py) accepts loose `Scripts.rxdata`, `Scripts.rvdata` or `Scripts.rvdata2`, not encrypted `.rgssad`, `.rgss2a` or `.rgss3a` archives. A partial report does not mean a game cannot start.

- `python3 -m rpgrimoire.ruby_scan /path/to/Scripts.rxdata` uses local Ruby, JSON and Ripper. `--rgss-only` narrows the inventory. `--ruby` selects a host executable. `MISSING` describes the host before preload; `POSSIBLE` requires receiver confirmation. `WARNING` calls for semantic review. `PARTIAL` means parsing or decoding was incomplete.
- `python3 -m rpgrimoire.win_preflight /path/to/Scripts.rxdata` simulates the default profile with Ruby's syntax tree. It reports literal Win32 calls and distinguishes replaced, accepted, conditional, dynamic and rejected calls. Exit 2 signals incomplete or unresolved inspection. The game scripts are not executed.

The host Ruby version is not necessarily the one embedded in mkxp-z. Check `[rpgrimoire] runtime:` in the launch log. Game scripts can be available to the in-memory preload even when offline tools cannot see them.

## Runtime policy

`mkxp.win32_compat` enables the [preload](../src/rpgrimoire/vxace_compat.rb) for VX Ace. XP and VX also require `mkxp.legacy_rgss`. Both flags default to true. Compatibility changes are in memory, not edits to game scripts.

Missing legacy methods can be supplied by shims: `Array#nitems` counts non-nil entries, `Array#choice` samples an item, `Hash#index` looks up a key by value, `Object#type` returns the class and `File.exists?` / `Dir.exists?` delegate to current methods. Check byte indexing, character literals and custom input extensions separately. A syntax scan cannot prove equivalent semantics.

Selected keyboard, timing and display calls are mapped to RGSS facilities. Client-relative mouse emulation is opt-in with `mkxp.mouse` set to `client`. Registry access, process memory, arbitrary DLLs and full Windows graphics or media APIs are not emulated. Do not assume a stub implements a missing feature. Use the logged section, DLL and function to isolate a dependency.

## Audio wrappers

`mkxp.fmod_fallback` allows recognized wrappers to use RGSS Audio. `mkxp.linker` defaults to `auto`; `off` disables linker handling. Mixed gameplay and library sections may be refused to avoid discarding game logic. The Hiretsukan FMOD Ex case allows narrowly recognized literal read-only `File.open` calls for loop data, not arbitrary file operations. Review [loop limitations](audio-compat.md) before comparing playback.
