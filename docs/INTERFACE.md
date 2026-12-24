# Desktop and shortcuts

The window is a stockbook, built with Qt Widgets through PySide6. From top to bottom:

- **Header:** wordmark, search, Add folder, Scan (Cancel while scanning), Commands and Settings.
- **Album tabs:** All games, Favorites, Recently played; beside them the engine filter, the sort order and the grid/list switch.
- **Page:** stamps on card strips (grid) or a numbered catalogue (list). While scanning, a mail-sorting bar with a Cancel button appears above it.
- **Letter:** the selected game with Play, Favorite, Properties, Details and the game menu (also on right click).
- **Footer:** shown and total games, favorites and the clock (hidden on very short windows).

Cover width and height in Settings are the largest stamp art size; small windows print smaller stamps. Pixel art is enlarged with hard edges. Buttons lose their text, the enlarged stamp and secondary lines disappear as the window shrinks, down to 340 x 420. Resting the pointer on a game selects it (never while several games are selected).

Reduce motion stops the postmark, stripe and fade animations. Themes: dark, light, system and high contrast, each with a lavender or mint accent. The focus outline is separate from the accent colour. Fonts ship in [rpglaunch/ui/fonts](../rpglaunch/ui/fonts) with their licenses.

Settings shows a numbered, grouped index beside the form (above it on narrow windows). Errors, confirmations, properties and commands share the same airmail form.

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

## Keyboard

Tab and Shift+Tab move between the header, tabs, filters, page and letter; Return or Space activates the focused button. Arrows move across stamps. Escape closes Details, then clears the search, engine filter and tab.

## Fallbacks

An import failure in the Qt frontend selects Tkinter. Tk is a smaller interface, not a second implementation of every desktop feature.
