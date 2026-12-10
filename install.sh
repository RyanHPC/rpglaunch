#!/usr/bin/env bash
# Dependencies for Garuda/Arch. Compiles nothing.
set -euo pipefail

echo "== pacman (official repositories) =="
sudo pacman -S --needed python pyside6 tk wine wine-gecko wine-mono \
    winetricks ffmpeg gst-plugins-base gst-plugins-good gst-plugins-bad \
    gst-plugins-ugly gst-libav

AUR=""
for h in paru yay; do
    command -v "$h" >/dev/null 2>&1 && AUR="$h" && break
done

if [ -z "$AUR" ]; then
    echo "!! No paru/yay found. Install manually: easyrpg-player easyrpg-rtp nwjs-bin"
    exit 0
fi

echo "== AUR via $AUR =="
"$AUR" -S --needed easyrpg-player easyrpg-rtp nwjs-bin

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
