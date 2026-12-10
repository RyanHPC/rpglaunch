# Compatibility Notes

Last updated: 2026-12-10
RPGLaunch version: 0.1.6

Test system: Arch-based Linux, Wayland with XWayland, Intel Raptor Lake-P plus NVIDIA, glibc 2.44.

Tested means a real game was opened through the launcher, with no manual flags, and image, sound, and keyboard were checked. No real game means only detection and the launch plan were verified.

## Summary

| Engine | Automatic runner | Alternative | Status |
|---|---|---|---|
| RPG Maker 2000 | EasyRPG Player | Wine manual override | Tested |
| RPG Maker 2003 | EasyRPG Player | Wine manual override | No real game |
| RPG Maker XP | mkxp-z 2.4.0 | Wine | No real game |
| RPG Maker VX | mkxp-z 2.4.0 | Wine | No real game |
| RPG Maker VX Ace | mkxp-z 2.4.0 | Wine | Tested, Wine preferred for one game |
| RPG Maker MV | NW.js 0.29.4 dedicated | Wine | Tested |
| RPG Maker MZ | System NW.js | Wine | Tested |

## Overriding the automatic choice

The automatic choice can be replaced temporarily or saved per game:

- GUI: right click the game, then Force runner. The choice is saved.
- CLI: `rpgl run <game> --runner <name>` applies only to that run.
- CLI: `rpgl set-runner <game> <runner>` saves a permanent override.
- CLI: `rpgl clear-runner <game>` removes the saved override.
- `rpgl list` marks saved overrides; `rpgl list --json` includes the `runner_override` field.

## RPG Maker 2000/2003

Default: EasyRPG Player, even when the game has videos.

Known limitation: EasyRPG does not play .avi cutscenes. It skips those scenes and the game continues. The video files are left untouched on disk.

Why not Wine: on XWayland with NVIDIA, RPG_RT.exe tries to change resolution through DirectDraw, the mode switch fails, and the game appears small in the corner of a black screen with an extra white window. F4, the Window argument, Wine virtual desktop, gamescope, and cnc-ddraw did not fix that case.

On other systems Wine may work and play the cutscenes. To try it, force the Wine runner for that game.

## RPG Maker XP/VX/VX Ace

Default: mkxp-z 2.4.0.

The launcher writes mkxp.json next to the mkxp-z binary, never inside the game folder, and sets the correct RGSS version: 1 for XP, 2 for VX, and 3 for VX Ace.

Environment used:

- LD_LIBRARY_PATH points to the mkxp-z folder, because libruby has no RPATH.
- SDL_VIDEO_X11_FORCE_EGL=1 is set by default because GLX context creation failed on the test system.

Known limitation: games that ship their own fonts can render smaller or lower quality text under mkxp-z. One VX Ace game looked better under Wine and is saved with a Wine preference.

## RPG Maker MV

Default: a dedicated NW.js 0.29.4 runtime, separate from the system NW.js.

rpgl doctor --net downloads this runtime when it is missing.

Why not the system NW.js: version 0.120.0 aborts with SIGABRT on MV 1.6.1. Under Wine the game hangs at Now Loading.

Compatibility settings applied by the launcher:

- GLIBC_TUNABLES=glibc.rtld.execstack=2, because libnode.so requests an executable stack.
- A minimal fontconfig file using DejaVu fonts, because the modern system configuration crashes the old runtime.
- --use-gl=egl, because GLX fails.
- A separate --user-data-dir per game, to avoid conflicts with profiles created by newer NW.js versions.

Only one MV game has been measured. Very old MV versions or games with native plugins may need a different runtime.

## RPG Maker MZ

Default: the system NW.js runtime. MZ never uses the dedicated MV runtime.

## Messages that are not errors

- InitializeSandbox() called with multiple threads in process gpu-process: harmless warning from NW.js.
- MESA-EGL warnings under Wine: do not necessarily stop the game.
- Exit code 130: the process was interrupted with Ctrl+C.
