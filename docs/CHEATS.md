# Experimental in-game tools

**Off by default. Back up saves first.** Open Commands (Ctrl+K) → Advanced → Cheats (or type “cheats”), or use Properties → Cheats & speed for one game. Enable `cheats.enable_cheats` and restart the game to pick up changes. `backup_saves` copies recognized standard saves before supported sessions, not every custom save format. Menu changes affect memory; saving afterward can make them permanent.

| Default | Action |
| --- | --- |
| F6 | Show or hide the initially hidden toolbar |
| F10 | Open the menu; `auto` chooses the first unused key from F10, F9, F11, Tab |
| F7 | Cycle speed from 1× to 4× |
| F8 | Hold turbo (default 4×) |
| Insert / Delete | Change toolbar mode / toggle floating focus |
| Left, Right, Enter | Choose and activate a toolbar action |
| Enter or Z / Esc or X | Confirm / back |

The four configurable hotkeys must be distinct and use F6–F11 or Tab. `toolbar_visible` remains accepted for compatibility. The modal toolbar can pause the scene; use the speed key without opening it. Audio, timers, plugins and parallel scripts may continue. RGSS pause depends on the game's input loop.

`speed_indicator` chooses how a speed change is shown: `toolbar` (default) turns the speed icon green and, while the toolbar is hidden, shows a short notice; `toast` only shows the notice; `both` does both; `off` shows nothing.

## Menu and navigation

The toolbar offers quit confirmation, restart, volume, help, speed, menu and preferences. Restart and volume depend on runtime support. See [Volume](#volume). Use the menu for level, gold, items, weapons and armor. Switches toggle with Enter; Left/Right adjust integer variables. These changes can break event logic.

Navigate with arrows, wheel, Home/End or Page Up/Down. Quantity starts at one; Left/Right change it by one, Up/Down by ten. Custom entry uses digits, Backspace and Enter. `keep_menu` returns to the list after a message. If double taps trigger unwanted scrolling, try `auto_scroll` set to `single` or `off`. `scroll_delay` is measured in milliseconds.

## Volume

The volume entry changes music and sound effects together, in steps of 10, for the current session.

- **mkxp-z** has no master volume. The level (0-100%) is a percentage of what the game itself asks for, so it can lower the sound but never go above the game's own level. Music (BGM) and background sounds (BGS) change at once; a jingle (ME) or effect (SE) already playing keeps its level until the next one. Videos played with `Graphics.play_movie` are not affected. A game script that replaces `Audio` without calling the original escapes the control. The launch log records each change.
- **NW.js (MV/MZ):** the four volume options of the game move by the same step, starting from your current values. The number shown is the loudest of the four.

## Runner limits

- **mkxp-z:** Ruby preload, sprite toolbar and game-window adapters. Optional `integer_scaling` can leave borders. Custom scripts may replace the expected window classes.
- **NW.js:** temporary package and SVG toolbar on standard MV/MZ projects. Custom plugins can intercept keys. Both implementations may fall back to simpler windows; glyphs and layout are not guaranteed.
- **EasyRPG:** no injected toolbar or inventory editor. Properties shows a reference guide. Check Player controls for F/G speed, F1 settings and F9 debug in TestPlay where supported.
- **Wine:** no injected tools. Look for `[rpgrimoire-speed]` in supported runtime logs when diagnosing activation. Stub tests do not certify every game's windows or timing.
