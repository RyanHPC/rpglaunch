# Desktop and shortcuts

The main window hosts `Library.qml` through PySide6. The selection drives the full-window cover. `Backdrop.qml` loads it asynchronously and `Signal.qml` draws the fallback skyline. Reduce motion disables the cover blend. The Jersey font ships with its [license](../rpglaunch/ui/lumen/Jersey-OFL.txt).

## Library workflow

Add a library folder, scan it and filter by engine, favorites or recent play. Sort by name, last play, play count, engine or date added. Select a game to see its actions. Use Details for inspection and Properties for overrides. Escape backs out of search or menus.

| Default key | Action |
| --- | --- |
| Ctrl+K / F1 | Commands / shortcut help |
| Ctrl+F / Ctrl+O / F5 | Search / add folder / scan |
| Return / Alt+Return | Play / properties |
| Ctrl+D / F2 / Del | Favorite / rename / remove from library |
| Ctrl+, / Ctrl+L / Ctrl+Q | Settings / log / quit |

These are [launcher defaults](../rpglaunch/shortcuts.py), not in-game bindings. Search and menus can take priority over game actions.

Removal changes the library, not game files or saves. The default ignore policy prevents a removed game from returning on the next scan. Restore ignored entries before rescanning. A partial scan does not discard missing entries; check disconnected drives before cleaning them up.

## Fallbacks

Quick uses shared Qt models, actions and settings. `Fields.qml` and `Entries.qml` provide dialogs. A failure constructing the Quick window falls back to the Qt Widgets window. An import failure in the Qt frontend selects Tkinter instead. Tk is a smaller interface, not a second implementation of every Quick feature.
