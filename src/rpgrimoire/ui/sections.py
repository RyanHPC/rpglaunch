"""Presentation groups, independent of storage paths and Qt."""
from .. import config

GROUPS = {
    'Appearance': 'ui', 'Library': '', 'Shortcuts': 'shortcuts',
    'Cheats': 'cheats', 'Speed & scrolling': 'speed', 'Toolbar': 'toolbar',
    'Audio': 'audio', 'Movies': 'movies', 'Preferred': 'preferred',
    'EasyRPG': 'easyrpg', 'mkxp-z': 'mkxp', 'Wine': 'wine',
    'Runners': 'runner_paths', 'Advanced': 'advanced', 'Diagnostics': 'tools',
}


def section(path, key):
    if path == 'cheats':
        if key in config.cheats.HOTKEYS:
            return 'shortcuts'
        if key in ('turbo_factor', 'speed_hud', 'auto_scroll', 'scroll_delay', 'speed_indicator'):
            return 'speed'
        if key in ('toolbar_visible', 'floating_menu', 'toast_seconds', 'keep_menu'):
            return 'toolbar'
        if key == 'integer_scaling':
            return 'mkxp'
    # `video` is configured in config.json only; it adds no settings page.
    if path in ('casefix', 'video') or (path == 'mkxp' and key in (
            'win32_compat', 'legacy_rgss', 'zeus', 'appdata', 'force_egl')):
        return 'advanced'
    if key == 'soundfont':
        return 'audio'
    if path == 'ui' and key in ('order', 'remove'):
        return ''
    return path
