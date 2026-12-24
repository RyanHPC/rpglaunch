# Desktop and shortcuts

The main window hosts `Library.qml` through PySide6 and keeps as little on screen as it can: the name, a magnifier and a menu button (`≡`); the library, led by one view button; and the selected game as a large cover with its title, Play, Favorite and `•••`. The library sits beside the selected game, or below it in portrait windows. The Jersey font ships with its [license](../rpglaunch/ui/lumen/Jersey-OFL.txt).

| To reach | Mouse | Keyboard |
| --- | --- | --- |
| Search | magnifier | Ctrl+F |
| Every command, Settings, Scan, Add folder | `≡` | Ctrl+K |
| Shelves, engine filter, sort order, grid or list | view button (“All games ▾”) | Alt+1–3, Ctrl+1 / Ctrl+2, or the menus |
| Details (engine, path, plays, last played, cover size, notes) | `•••` → Details | Ctrl+3 |
| Actions on a game | `•••` or right-click | Menu key or Shift+F10 |
| Shortcut list | `≡` → Help | F1 |

The clock and the number of games are at the foot of the command menu. A status line appears only while a scan or a game is running.

## Covers

Covers are never cropped or stretched. `lumen_art.py` renders them at device-pixel size: whole multiples use nearest-neighbour scaling (preferred when it costs less than about 16% of the size), other enlargements use nearest-neighbour followed by a slight smooth reduction, and reductions or images over 960 px are scaled smoothly. `Backdrop.qml` shows a blurred, darkened copy behind the whole window. Games without a usable title image (including the plain gradient written during scans) get a drawn card, and `Signal.qml` draws the skyline behind them. Cover files are only read. Reduce motion disables the cross-fade, scan line, hover fade and menu fade.

## Library workflow

Add a library folder, scan it and filter by engine, favorites or recent play. Sort by name, last play, play count, engine or date added. Grid (Ctrl+1) shows whole covers without captions, in whole rows; List (Ctrl+2) shows one title per line. `cover_w` and `cover_h` set the card size and shape, and `density` tightens both; short windows add a column so two rows still fit. The title of the selected game is shown beside its cover, with its parent folder when the title is unclear or repeated. A game without a title image gets a drawn card with its name on it. Escape backs out of search or menus. A menu opened from a button with the keyboard returns the focus to that button.

| Default key | Action |
| --- | --- |
| Arrows, Home/End, Page Up/Down | Move through the library |
| Tab / Shift+Tab, then Return or Space | Focus and press a control |
| Ctrl+1 / Ctrl+2 / Ctrl+3 | Grid / list / details |
| Ctrl+K / F1 | Commands / shortcut help |
| Ctrl+F / Ctrl+O / F5 | Search / add folder / scan |
| Return / Alt+Return | Play / properties |
| Ctrl+D / F2 / Del | Favorite / rename / remove from library |
| Ctrl+, / Ctrl+L / Ctrl+Q | Settings / log / quit |

These are [launcher defaults](../rpglaunch/shortcuts.py), not in-game bindings. Search and menus can take priority over game actions.

Removal changes the library, not game files or saves. The default ignore policy prevents a removed game from returning on the next scan. Restore ignored entries before rescanning. A partial scan does not discard missing entries; check disconnected drives before cleaning them up.

## Fallbacks

Quick uses shared Qt models, actions and settings. `Fields.qml` and `Entries.qml` provide dialogs. A failure constructing the Quick window falls back to the Qt Widgets window. An import failure in the Qt frontend selects Tkinter instead. Tk is a smaller interface, not a second implementation of every Quick feature.
