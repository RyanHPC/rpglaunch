"""Reversible lowercase symlinks for NW.js on case-sensitive Linux filesystems."""
import os
from pathlib import Path

REGISTRY = ".rpgl/links.rpgl-case"
ASSET_DIRS = ("img", "audio", "data", "fonts", "movies", "js")


def _asset_roots(game_root):
    roots = []
    for base in (game_root, game_root / "www"):
        if not base.is_dir():
            continue
        for name in ASSET_DIRS:
            hit = next((p for p in base.iterdir()
                        if p.is_dir() and p.name.lower() == name), None)
            if hit:
                roots.append(hit)
    return roots


def apply(game_root, log):
    game_root = Path(game_root)
    reg = game_root / REGISTRY
    made = []
    for root in _asset_roots(game_root):
        for dirpath, _dirs, files in os.walk(root):
            folder = Path(dirpath)
            for name in files:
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
    if made:
        reg.parent.mkdir(parents=True, exist_ok=True)
        with reg.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(made) + "\n")
    return len(made)


def undo(game_root):
    game_root = Path(game_root)
    reg = game_root / REGISTRY
    if not reg.exists():
        return 0
    n = 0
    for line in reg.read_text(encoding="utf-8").splitlines():
        link = game_root / line.strip()
        if line.strip() and link.is_symlink():
            try:
                link.unlink()
                n += 1
            except OSError:
                pass
    reg.unlink(missing_ok=True)
    return n
