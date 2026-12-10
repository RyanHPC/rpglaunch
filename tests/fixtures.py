"""Fake game folders. No real RPG Maker file is used."""
import json
import struct
import zlib
from pathlib import Path


def _touch(path, size=64):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0" * size)
    return path


def _mk(root):
    root.mkdir(parents=True, exist_ok=True)
    return root


def rm2k(root, movies=0, movie_size=100_000, junk_movies=False):
    _mk(root)
    _touch(root / "RPG_RT.ldb")
    _touch(root / "RPG_RT.lmt")
    _touch(root / "RPG_RT.exe", 2048)
    (root / "RPG_RT.ini").write_text("[RPG_RT]\nGameTitle=Teste\n")
    _touch(root / "Title" / "title.png")
    for i in range(movies):
        _touch(root / "Movie" / f"intro{i}.avi", movie_size)
    if junk_movies:
        _touch(root / "Movie" / "do not delete", 0)
        _touch(root / "Movie" / "easyrpg_log.txt", 300)
        _touch(root / "Movie" / "tiny.avi", 512)
    return root


def rm2k3(root, **kw):
    rm2k(root, **kw)
    _touch(root / "BattleCharSet" / "hero.png")
    _touch(root / "Frame" / "frame.png")
    return root


def rmxp(root, archive=False):
    _mk(root)
    (root / "Game.ini").write_text("[Game]\nLibrary=RGSS104E.dll\n")
    _touch(root / "Game.exe", 4096)
    if archive:
        _touch(root / "Game.rgssad", 4096)
    else:
        _touch(root / "Data" / "Scripts.rxdata")
        _touch(root / "Data" / "Actors.rxdata")
    _touch(root / "Graphics" / "Titles" / "001-Title01.png")
    return root


def rmvx(root, archive=False):
    _mk(root)
    (root / "Game.ini").write_text("[Game]\nLibrary=RGSS202E.dll\n")
    _touch(root / "Game.exe", 4096)
    if archive:
        _touch(root / "Game.rgss2a", 4096)
    else:
        _touch(root / "Data" / "Scripts.rvdata")
    return root


def rmvxace(root, archive=False):
    _mk(root)
    (root / "Game.ini").write_text("[Game]\nLibrary=System\\RGSS301.dll\n")
    _touch(root / "Game.exe", 4096)
    if archive:
        _touch(root / "Game.rgss3a", 4096)
    else:
        _touch(root / "Data" / "Scripts.rvdata2")
    _touch(root / "Graphics" / "Titles1" / "Castle.png")
    return root


def rmmv(root, www=True):
    _mk(root)
    base = root / "www" if www else root
    pkg = {"name": "", "main": "www/index.html" if www else "index.html",
           "window": {"title": "MV Teste"}}
    (root / "package.json").write_text(json.dumps(pkg))
    _touch(base / "index.html")
    _touch(base / "js" / "rpg_core.js")
    _touch(base / "js" / "rpg_managers.js")
    _touch(base / "img" / "titles1" / "Book.png")
    _touch(base / "img" / "pictures" / "UpperCase.PNG")
    _touch(root / "Game.exe", 8192)
    return root


def rmmz(root):
    _mk(root)
    pkg = {"name": "", "main": "index.html", "window": {"title": "MZ"}}
    (root / "package.json").write_text(json.dumps(pkg))
    _touch(root / "index.html")
    _touch(root / "js" / "rmmz_core.js")
    _touch(root / "js" / "rmmz_managers.js")
    _touch(root / "img" / "titles1" / "Castle.png")
    _touch(root / "effects" / "Texture" / "x.png")
    return root


def xyz_image(path, width=4, height=2):
    palette = bytes(b for i in range(256) for b in (i, 255 - i, 128))
    idx = bytes((x + y) % 256 for y in range(height) for x in range(width))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"XYZ1" + struct.pack("<HH", width, height)
                     + zlib.compress(palette + idx))
    return path


def not_a_game(root):
    _mk(root)
    _touch(root / "readme.txt", 10)
    _touch(root / "photo.jpg", 10)
    return root
