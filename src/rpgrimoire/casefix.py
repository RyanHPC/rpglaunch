"""Reversible lowercase symlinks for NW.js on case-sensitive Linux filesystems."""
import os
from pathlib import Path

from . import config

REGISTRY = ".rpgrimoire/links.rpgrimoire-case"
# Written into game folders before the rename: still extended and undone.
LEGACY_REGISTRY = ".rpgl/links.rpgl-case"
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


def _registry(game_root):
    """The registry this game uses: the old one until a new one exists."""
    if not os.path.lexists(game_root / REGISTRY) and os.path.lexists(game_root / LEGACY_REGISTRY):
        return LEGACY_REGISTRY
    return REGISTRY


def _registry_problem(game_root, registry):
    """Why the link registry inside the game cannot be trusted, or "".

    A downloaded game may ship `.rpgrimoire` or the registry as a link:
    writing the registry would then append lines made of the game's own file names to any
    file the user can write (for example ~/.bashrc)."""
    folder = (game_root / registry).parent
    reg = game_root / registry
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        return f"{folder} is a link or not a folder"
    if reg.is_symlink() or (reg.exists() and not reg.is_file()):
        return f"{reg} is a link or not a regular file"
    return ""


def apply(game_root, log):
    game_root = Path(game_root)
    registry = _registry(game_root)
    reg = game_root / registry
    problem = _registry_problem(game_root, registry)
    if problem:
        log(f"casefix: refused, no links created: {problem}; delete it if "
            "you did not create it")
        return 0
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
                path = str(link.relative_to(game_root))
                if path.splitlines() != [path]:
                    # The registry holds one path per line; undo() could not
                    # remove this link.
                    log(f"casefix: path with a line break skipped: {path!r}")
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
        # Replaced, not appended to: a hard link to another file of the user
        # must not be written through.
        old = reg.read_bytes() if reg.exists() else b""
        config.atomic(reg, old + ("\n".join(made) + "\n").encode("utf-8", "surrogateescape"))
    return len(made)


def undo(game_root):
    game_root = Path(game_root)
    registries = [r for r in (REGISTRY, LEGACY_REGISTRY)
                  if os.path.lexists(game_root / r) or r == REGISTRY]
    # Both are checked before anything is removed.
    for registry in registries:
        problem = _registry_problem(game_root, registry)
        if problem:
            raise OSError(f"casefix: nothing undone: {problem}")
    n = 0
    for registry in registries:
        reg = game_root / registry
        if not reg.exists():
            continue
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
