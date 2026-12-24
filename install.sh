#!/usr/bin/env bash
# Dependencies for Garuda/Arch. Compiles nothing.
set -euo pipefail

if ! command -v pacman >/dev/null 2>&1; then
    echo "!! pacman not found: this script is for Arch/Garuda." >&2
    echo "   Install the equivalents of: python pyside6 tk wine winetricks ffmpeg" >&2
    echo "   gst-plugins-* with your distribution's package manager, then run ./rpgl doctor." >&2
    exit 1
fi

echo "== pacman (official repositories) =="
sudo pacman -S --needed python pyside6 tk wine wine-gecko wine-mono \
    winetricks ffmpeg gst-plugins-base gst-plugins-good gst-plugins-bad \
    gst-plugins-ugly gst-libav

mkxp_note() {
    cat <<'TXT'

mkxp-z has no package on Arch or the AUR. Options:
  a) AppImage with bundled RTPs:
     https://github.com/bakustarver/rpgmakermlinux-cicpoffs/releases/tag/mkxpz
     mkdir -p ~/.local/share/rpglaunch/runners
     mv mkxpz*.AppImage ~/.local/share/rpglaunch/runners/mkxpz.AppImage
     chmod +x ~/.local/share/rpglaunch/runners/mkxpz.AppImage
  b) ./rpgl doctor --net   (downloads the Kawariki tarball)

Wine prefix (only for fallback/overrides; first run can be slow):
  WINEPREFIX=~/.local/share/rpglaunch/wineprefix wineboot -u
TXT
}

AUR=""
for h in paru yay; do
    command -v "$h" >/dev/null 2>&1 && AUR="$h" && break
done

if [ -z "$AUR" ]; then
    echo "!! No paru/yay found. Install manually: easyrpg-player easyrpg-rtp nwjs-bin"
    mkxp_note
    exit 0
fi

echo "== AUR via $AUR =="
"$AUR" -S --needed easyrpg-player easyrpg-rtp nwjs-bin

mkxp_note
