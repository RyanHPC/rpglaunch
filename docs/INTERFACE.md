# Desktop and shortcuts

The main window hosts `Library.qml` through PySide6. The top bar has search, Settings and Commands; the library sits beside the selected game, or below it in portrait windows. The Jersey font ships with its [license](../rpglaunch/ui/lumen/Jersey-OFL.txt).

## Covers

Covers are never cropped or stretched. `lumen_art.py` renders them at device-pixel size: whole multiples use nearest-neighbour scaling (preferred when it costs less than about 16% of the size), other enlargements use nearest-neighbour followed by a slight smooth reduction, and reductions or images over 960 px are scaled smoothly. `Backdrop.qml` shows a blurred, darkened copy behind the whole window. Games without a usable title image (including the plain gradient written during scans) get a drawn card, and `Signal.qml` draws the skyline behind them. Cover files are only read. Reduce motion disables the cross-fade, scan line and menu fade.

## Library workflow

Add a library folder, scan it and filter by engine, favorites or recent play. Sort by name, last play, play count, engine or date added. Grid (Ctrl+1) shows whole covers and List (Ctrl+2) one game per line; `cover_w` and `cover_h` set the card size and shape, and `density` tightens both. Unclear or repeated titles show their parent folder. Select a game to see its actions; right-click, •••, the Menu key or Shift+F10 open its menu. Use Details for inspection and Properties for overrides. Escape backs out of search or menus.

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
