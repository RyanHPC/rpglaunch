# Desktop and shortcuts

The main window hosts `Library.qml` through PySide6 and keeps as little on screen as it can: the symbol, a magnifier and a menu button (`≡`); the library, led by one view button; and the selected game as a large cover with its title, Play, Favorite and `•••`. The library sits beside the selected game, or below it in portrait windows. The Jersey font ships with its [license](../src/rpgrimoire/ui/lumen/Jersey-OFL.txt).

| To reach | Mouse | Keyboard |
| --- | --- | --- |
| Search | magnifier | Ctrl+F |
| Application commands | `≡` | Ctrl+K |
| Shelves, engine filter, sort order, grid or list | view button (“All games ▾”) | Alt+1–3, Ctrl+1 / Ctrl+2, or the menus |
| Details (engine, path, plays, last played, cover size, notes) | `•••` → Properties, first page | Ctrl+3 |
| Actions on a game | `•••` or right-click | Menu key or Shift+F10 |
| Shortcut list | `≡` → Help | F1 |

The clock and the number of games are at the foot of the command menu. A status line appears only while a scan or a game is running.

## Menus

**Game menu** (`•••`, right-click, Menu key): Play (selected when it opens), Favorite, Cover ›, Rename, Open folder, Properties and, set apart at the end, Remove.

- **Cover ›** Change cover, Clear cover, Regenerate cover.

**Commands** (`≡`, Ctrl+K): Search, Add folder, Scan, View ›, Settings, Help › and, set apart, Advanced ›.

- **View ›** All games, Favorites, Recently played, Engine ›, Order ›, Grid, List and, when something is filtered, Clear filters. The view button above the library opens this same page.
- **Advanced ›** In-game shortcuts, Cheats, Cheat diagnostics, Log, Ignored games, Clean missing entries, Next game, Previous game, Quit.

Typing in Commands also finds the entries under View and Advanced. Right or Return opens a `›` entry; Left, `‹` or Esc go back one level; `×` or a click outside closes the menu.

## Settings and Properties

Both screens share one layout: pages grouped under **Basic** and **Advanced** on the left (a single page button when the window is narrow), one row per option with its name and a short sentence, and **Cancel** and **Save** always at the foot. Properties is titled with the name of the game.

| | Basic | Advanced |
| --- | --- | --- |
| Settings | Appearance, Library, Game screen, Sound, Cheats & speed, Keyboard shortcuts | Game programs, Program locations, In-game tools, Compatibility, Media files, Wine, Maintenance |
| Properties | Details, Playing, Cheats & speed | Compatibility, In-game tools (XP to MZ) |

- **Automatic.** An option you have not changed reads `Automatic · <value in effect>`. In Settings that is the built-in default; in Properties it is what the game inherits from Settings. A changed option shows your value and a **Use automatic** button.
- Fixed values are lists. Folders and files have **Browse…** (programs also **Detect**). Folder lists, fonts, forced audio files and environment variables are edited one item at a time, with no JSON and no separators.
- Nothing is written before **Save**. Cancel, Esc or closing the window with changes asks: Save, Discard or Keep editing. **Reset page**, **Reset all** and **Import** also change only the draft.
- Properties shows the options that have an effect on the game's engine. An option already overridden stays visible.
- A few expert options exist only in `config.json` ([reference](OPTIONS.md)): `video`, `mkxpz_urls`, `nwjs_version`, `nwjs_mv_version`, `audio.trackers`, `mkxp.mouse`, `mkxp.linker`, `mkxp.functions`, `nwjs_mv.force_egl`, and per-game `audio` and `mkxp` overrides. Saving keeps them.

| In Settings and Properties | |
| --- | --- |
| Tab / Shift+Tab | Next / previous control; the page list is one stop |
| Up / Down on the page list | Change page; Right or Return enters it |
| Ctrl+PageUp / Ctrl+PageDown, Ctrl+Tab | Previous / next page |
| Return or Space | Open a list, press a button, start recording a shortcut |
| Ctrl+F / Ctrl+S | Search all pages / save |
| Esc | One level back: recording, list, question, report, search, then the window |
| Delete or Backspace while recording | Clear the shortcut |

Animations are short (about 150 ms) and Reduce motion turns them off.

The code is in `ui/options.py` (catalog: page, label and help of every option, English and Portuguese), `ui/forms.py` (drafts, Automatic and saving; no Qt) and `ui/lumen_fields.py` with `Fields.qml`, `Entries.qml` and `Notice.qml`.

## Symbol

The mark in the top left corner is an original drawing: an eye made of two overhead cables, crossing where they are tied off. The iris is a ring with a broken connection, the pupil one square pixel, and each cable ends in a node. It takes the accent colour (lavender or mint) and its accessible name is “RPGrimoire”. `lumen_art.py` draws it in code.

The window icon, the fallback header and the [desktop entry](../assets/rpgrimoire.desktop) use the same eye, always lavender, centred in a square with a thin dark outline so that it also reads on light backgrounds. The source is [rpgrimoire.svg](../src/rpgrimoire/ui/assets/rpgrimoire.svg); `rpgrimoire.png` beside it is its 256 px rendering, so no SVG plugin is needed. A `symbol.png` of your own replaces only the corner mark.

The [README banner](images/rpgrimoire-banner-v5.svg) is a very dark purple CRT screen with the glitching eye above a typewriter wordmark: black letters with a thin white edge that follows their worn edges and a mottled blue-violet glow. The letters are paths (no font is loaded) taken from Special Elite, under the Apache License 2.0. With reduced motion requested it shows a still frame. It belongs to the README only; the launcher does not use it.

### Your own symbol

Save a PNG as `~/.config/rpgrimoire/symbol.png` (`$XDG_CONFIG_HOME/rpgrimoire/symbol.png` if that variable is set), then restart RPGrimoire or save the settings. Delete the file to get the eye back. No picture is shipped for this.

The drawing is not redone and its colours are kept:

- If the outer border is opaque and one flat colour (slight noise is tolerated), that colour is made transparent where it connects to the border. The same colour enclosed by the drawing stays. To keep a background, leave a transparent margin of at least 1 px around it.
- Empty borders are trimmed, and the picture is reduced keeping its proportions. It is never enlarged.
- Limits: PNG only, at most 8 MB, 4096 px per side and 16 million pixels, and no thinner than 8:1 after trimming.

A file that breaks a limit or cannot be read is ignored: the eye stays and a startup warning says why. The interface is dark, so a very dark symbol will be hard to see.

### Glitch

The eye or your picture breaks up continuously: red and blue drift apart, slices slip and scan lines roll, about nine frames a second from an endless sequence. It stops on the clean picture while the window is unfocused, while a game launched from the window is running, or with Reduce motion on. `symbol.py` builds the frames and `symbol_layer.py` paints them above the Qt Quick scene so the rest of the window is not rendered again (while a menu is open, the scene draws them so they sit under its veil).

## Covers

Covers are never cropped or stretched. `lumen_art.py` renders them at device-pixel size: whole multiples use nearest-neighbour scaling (preferred when it costs less than about 16% of the size), other enlargements use nearest-neighbour followed by a slight smooth reduction, and reductions or images over 960 px are scaled smoothly. `Backdrop.qml` shows a blurred, darkened copy behind the whole window. Games without a usable title image (including the plain gradient written during scans) get a drawn card, and `Signal.qml` draws the skyline behind them. Cover files are only read. A newly selected game dissolves in with a sweeping band and a short tear, its name's colours closing in, while the frame, name and buttons ease to the new size. Reduce motion disables these, the background cross-fade, the selection, hover, scroll bar and menu fades, scroll inertia and wheel easing, and the symbol's glitch.

## Library workflow

Add a library folder, scan it and filter by engine, favorites or recent play. Sort by name, last play, play count, engine or date added. Grid (Ctrl+1) shows whole covers in rows, each with its title on one line (cut with “…”); List (Ctrl+2) shows one title per line. `cover_w` and `cover_h` set the card size and shape, and `density` tightens both. Rows are stretched to fill the height, and a column is added when needed to show six games. Scrolling stops wherever it is left, with rows cut at either edge and faded there. Two fingers move the list one to one and it coasts after they lift (`Glide.qml`; Wayland sends no momentum of its own); a new touch or a click stops it, and the wheel eases into place. Covers passing under a resting pointer are not selected, and only keyboard navigation brings the list back to the selection. How far a swipe travels follows the compositor's touchpad settings. The title of the selected game is shown beside its cover; the folder path is in Properties → Details. A game without a title image gets a drawn card with its initials. Escape backs out of search or menus. A menu opened from a button with the keyboard returns the focus to that button.

| Default key | Action |
| --- | --- |
| Arrows, Home/End, Page Up/Down | Move through the library |
| Tab / Shift+Tab, then Return or Space | Focus and press a control |
| Ctrl+1 / Ctrl+2 / Ctrl+3 | Grid / list / details (in Properties) |
| Ctrl+K / F1 | Commands / shortcut help |
| Ctrl+F / Ctrl+O / F5 | Search / add folder / scan |
| Return / Alt+Return | Play / properties |
| Ctrl+D / F2 / Del | Favorite / rename / remove from library |
| Ctrl+, / Ctrl+L / Ctrl+Q | Settings / log / quit |

These are [launcher defaults](../src/rpgrimoire/shortcuts.py), not in-game bindings. Search and menus can take priority over game actions.

Removal changes the library, not game files or saves. The default ignore policy prevents a removed game from returning on the next scan. Restore ignored entries before rescanning. A partial scan does not discard missing entries; check disconnected drives before cleaning them up.

## Fallbacks

Quick uses shared Qt models, actions and saving code. A failure constructing the Quick window falls back to the Qt Widgets window, which keeps its simpler forms (the same saving and unsaved-changes question, not the pages above). An import failure in the Qt frontend selects Tkinter instead. Tk is a smaller interface, not a second implementation of every Quick feature.
