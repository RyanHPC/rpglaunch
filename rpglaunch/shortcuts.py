"""PortableText single-stroke keyboard policy; independent of Qt."""

DEFAULTS = {
    "Play": "Return",
    "Commands": "Ctrl+K",
    "Search": "Ctrl+F",
    "Scan": "F5",
    "Add folder": "Ctrl+O",
    "Settings": "Ctrl+,",
    "Remove": "Del",
    "Rename": "F2",
    "Favorite": "Ctrl+D",
    "Properties": "Alt+Return",
    "Log": "Ctrl+L",
    "Quit": "Ctrl+Q",
    "Help": "F1",
}


def conflicts(mapping):
    seen = {}
    for name, seq in mapping.items():
        key = seq.strip().casefold().replace("enter", "return").replace("delete", "del")
        if not key:
            continue
        if key in ("up", "down", "left", "right", "tab"):
            return name, key
        if key in seen:
            return seen[key], name
        seen[key] = name
    return None
