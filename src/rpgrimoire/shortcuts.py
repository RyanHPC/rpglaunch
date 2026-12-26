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

DEFAULTS.update({
    'Grid':'Ctrl+1', 'List':'Ctrl+2', 'Details':'Ctrl+3',
    'All games':'Alt+1', 'Favorites':'Alt+2', 'Recently played':'Alt+3',
    'Next game':'Ctrl+Down', 'Previous game':'Ctrl+Up',
    'Open folder':'', 'Change cover':'', 'Clear cover':'', 'Regenerate cover':'',
    'Cheats':'', 'Cheat diagnostics':'', 'In-game shortcuts':'',
    'Clean missing entries':'', 'Ignored games':''})


def normalize(value, fallback):
    import re
    if value == '':
        return ''
    if not isinstance(value,str):
        return fallback
    parts=value.split('+')
    mods=[s.title() for s in parts[:-1]]
    order=['Meta','Ctrl','Alt','Shift']
    if len(set(mods)) != len(mods) or not set(mods)<=set(order):
        return fallback
    key=parts[-1].title()
    key={'Delete':'Del','Enter':'Return','Pgup':'PgUp','Pgdown':'PgDown'}.get(key,key)
    if not re.fullmatch(r'[A-Z0-9,./;=\[\]`\x27\\-]|F(?:[1-9]|[12][0-9]|3[0-5])|Up|Down|Left|Right|Return|Del|Space|Home|End|PgUp|PgDown|Ins|Tab',key):
        return fallback
    if not mods and key in ('Up','Down','Left','Right','Tab'):
        return fallback
    return '+'.join([m for m in order if m in mods]+[key])


def swap(mapping, name, other):
    mapping[name],mapping[other]=mapping[other],mapping[name]
