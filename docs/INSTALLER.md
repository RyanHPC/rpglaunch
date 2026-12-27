# What the installer will need

Not built yet. These are the requirements found while organizing the repository.

- **Entry point.** `python -m rpgrimoire` moves the folders of the old name before anything else is imported. A console script pointing at `rpgrimoire.cli:main` would skip that; add a launcher function around `__main__.py` first.
- **Package files.** Python modules, the `*.rb` and `*.js` scripts (passed to runners by path, so they must be real files), `ui/assets/`, `ui/lumen/` (QML, font and its license).
- **Dependencies.** `python`, `pyside6`, `qt6-svg`; optional `tk`, `wine`, `ffmpeg`, `mpv`, the `gst-plugins-*` listed in `install.sh`; from the AUR, `easyrpg-player`, `easyrpg-rtp`, `nwjs-bin`.
- **Desktop integration.** `assets/rpgrimoire.desktop` expects an `rpgrimoire` command on `PATH` and an icon named `rpgrimoire` (install the PNG under `hicolor/256x256/apps` and the SVG under `hicolor/scalable/apps`).
- **Licenses.** `LICENSE` and `Jersey-OFL.txt`.
- **User data.** Never create, move or delete anything in the XDG folders at install or removal time.
- **Checkout use.** `./rpgrimoire` must keep working without installing.

