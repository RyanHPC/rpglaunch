"""Reversible lowercase symlinks for NW.js on case-sensitive Linux filesystems."""
import os
from pathlib import Path

REGISTRY = ".rpgl/links.rpgl-case"
ASSET_DIRS = ("img", "audio", "data", "fonts", "movies", "js")


def _asset_roots(game_root):
    roots = []
    bases = [game_root] + [p for p in game_root.iterdir()
                           if p.name.lower() == "www" and not p.is_symlink()]
    for base in bases:
        if not base.is_dir():
            continue
        for name in ASSET_DIRS:
            hit = next((p for p in base.iterdir()
                        if not p.is_symlink() and p.is_dir() and p.name.lower() == name), None)
            if hit:
                roots.append(hit)
    return roots


def apply(game_root, log):
    game_root = Path(game_root)
    reg = game_root / REGISTRY
    made = []
    for root in _asset_roots(game_root):
        for dirpath, dirs, files in os.walk(root, topdown=False):
            folder = Path(dirpath)
            for name in sorted(files + dirs):
                if (folder / name).is_symlink():
                    continue
                low = name.lower()
                if low == name:
                    continue
                link = folder / low
                if link.exists() or link.is_symlink():
                    continue
                try:
                    link.symlink_to(name)
                    made.append(str(link.relative_to(game_root)))
                except OSError as exc:
                    log(f"casefix: {link}: {exc}")
        alias = root.with_name(root.name.lower())
        if not alias.exists() and not alias.is_symlink():
            try:
                alias.symlink_to(root.name)
                made.append(str(alias.relative_to(game_root)))
            except OSError as exc:
                log(f"casefix: {alias}: {exc}")
    if made:
        reg.parent.mkdir(parents=True, exist_ok=True)
        with reg.open("a", encoding="utf-8", errors="surrogateescape") as fh:
            fh.write("\n".join(made) + "\n")
    return len(made)


def undo(game_root):
    game_root = Path(game_root)
    reg = game_root / REGISTRY
    if not reg.exists():
        return 0
    n = 0
    for line in reg.read_text(encoding="utf-8", errors="surrogateescape").splitlines():
        link = game_root / line
        if not link.parent.resolve().is_relative_to(game_root.resolve()):
            continue
        if line and link.is_symlink():
            try:
                link.unlink()
                n += 1
            except OSError:
                pass
    reg.unlink(missing_ok=True)
    return n
