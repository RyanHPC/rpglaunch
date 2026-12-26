"""Display-independent library policies."""

import os


def visible(games, query="", engine="", shelf="all", order="name"):
    q = query.strip().casefold()
    rows = [
        g
        for g in games
        if (not engine or g.engine == engine)
        and (shelf != "favorites" or g.favorite)
        and (shelf != "recent" or g.last_played)
        and q in " ".join((g.title, g.name, g.path, g.engine, g.label)).casefold()
    ]
    rows.sort(key=lambda g: g.title.casefold())
    key = {
        "recent": lambda g: -g.last_played,
        "plays": lambda g: -g.play_count,
        "engine": lambda g: g.label,
        "added": lambda g: -g.added,
    }.get(order)
    return sorted(rows, key=key) if key else rows


def exclude(games, ignored):
    ids = {g.gid for g in ignored}
    paths = {os.path.normpath(g.path) for g in ignored}
    return [
        g for g in games if g.gid not in ids and os.path.normpath(g.path) not in paths
    ]
