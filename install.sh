#!/usr/bin/env bash
# Dependencias no Garuda/Arch. Nao compila nada.
set -euo pipefail

echo "== pacman (repos oficiais) =="
sudo pacman -S --needed python pyside6 tk wine wine-gecko wine-mono \
    winetricks ffmpeg gst-plugins-base gst-plugins-good gst-plugins-bad \
    gst-plugins-ugly gst-libav

AUR=""
for h in paru yay; do
    command -v "$h" >/dev/null 2>&1 && AUR="$h" && break
done

if [ -z "$AUR" ]; then
    echo "!! Sem paru/yay. Instale manualmente: easyrpg-player easyrpg-rtp nwjs-bin"
    exit 0
fi

echo "== AUR via $AUR =="
"$AUR" -S --needed easyrpg-player easyrpg-rtp nwjs-bin

cat <<'TXT'

mkxp-z NAO tem pacote no Arch nem no AUR. Opcoes:
  a) AppImage com RTPs embutidos:
     https://github.com/bakustarver/rpgmakermlinux-cicpoffs/releases/tag/mkxpz
     mkdir -p ~/.local/share/rpglaunch/runners
     mv mkxpz*.AppImage ~/.local/share/rpglaunch/runners/mkxpz.AppImage
     chmod +x ~/.local/share/rpglaunch/runners/mkxpz.AppImage
  b) ./rpgl doctor --net   (tenta o tarball do Kawariki)

Wine prefix (only for fallback/overrides; first run can be slow):
  WINEPREFIX=~/.local/share/rpglaunch/wineprefix wineboot -u
TXT
