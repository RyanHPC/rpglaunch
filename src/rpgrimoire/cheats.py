"""Versioned launch contract. Pure settings policy and opt-in filesystem adapters."""
KEYS = ('F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'Tab')
DEFAULTS = {'enable_cheats': False, 'backup_saves': False, 'cycle_speed': 'F7', 'hold_turbo': 'F8',
            'turbo_factor': '4x', 'speed_hud': True, 'test_play': False,
            'toolbar_key': 'F6', 'menu_key': 'auto', 'toolbar_visible': False, 'floating_menu': False,
            'speed_indicator': 'toolbar', 'toast_seconds': 2,
            'auto_scroll': 'double', 'scroll_delay': 100, 'keep_menu': False,
            'integer_scaling': False}
HOTKEYS = ('cycle_speed', 'hold_turbo', 'toolbar_key', 'menu_key')


def validate(options):
    merged = {**DEFAULTS, **options}
    used = [merged[k] for k in HOTKEYS[:-1]]
    if merged['menu_key'] == 'auto':
        merged['menu_key'] = next(k for k in ('F10','F9','F11','Tab') if k not in used)
    used.append(merged['menu_key'])
    if any(k not in KEYS for k in used) or len(set(used)) != len(used):
        raise ValueError(' / '.join(HOTKEYS))
    return merged


def contract(cfg):
    opts = validate(cfg.get('cheats', {}))
    if opts['enable_cheats'] is not True:
        return None
    spec = 'v1:{cycle_speed}:{hold_turbo}:{turbo_factor}:{hud}'.format(
        hud=int(opts['speed_hud']), **{k: opts[k] for k in DEFAULTS})
    extra = (opts['toolbar_key'], opts['menu_key'], str(int(opts['toolbar_visible'])),
             opts['speed_indicator'], str(opts['toast_seconds']))
    tuned = any(opts[k] != DEFAULTS[k] for k in ('auto_scroll','scroll_delay','keep_menu'))
    if tuned or opts['floating_menu'] or cfg.get('ui', {}).get('language') == 'pt-BR':
        lang = 'pt-BR' if cfg.get('ui', {}).get('language') == 'pt-BR' else 'en'
        extra += (str(int(opts['floating_menu'])), lang)
    if tuned:
        extra += (opts['auto_scroll'], str(opts['scroll_delay']), str(int(opts['keep_menu'])))
    if extra == ('F6', 'F10', '0', 'toolbar', '2'):
        return spec
    return spec + ':' + ':'.join(extra)


def debug_args(cfg):
    opts = cfg.get('cheats', {})
    return ['--test-play'] if (opts.get('enable_cheats') is True and
                               opts.get('test_play') is True) else []


def nw_overlay(package, cache, spec):
    """Create a fresh package outside the project. Never delete unknown saves."""
    import json
    import tempfile
    from pathlib import Path
    package = Path(package).resolve()
    cache = Path(cache).resolve()
    if cache == package or package in cache.parents:
        raise ValueError('cache inside project')
    data = json.loads((package / 'package.json').read_text(encoding='utf-8-sig'))
    main = data['main']
    if main not in ('index.html', 'www/index.html') or not (package / main).is_file():
        raise ValueError('nonstandard NW main')
    if any(k in data for k in ('inject_js_end', 'inject-js-end', 'node-main', 'node_main')):
        raise ValueError('custom NW initialization')
    if main == 'index.html' and not (package / 'save').is_dir():
        raise ValueError('missing save directory; launch normally first')
    output = Path(tempfile.mkdtemp(prefix='rpgrimoire-speed-', dir=cache))
    for child in package.iterdir():
        if child.name != 'package.json':
            (output / child.name).symlink_to(child)
    script = 'rpgrimoire-speed.js'
    with (output / script).open('x', encoding='utf-8') as f:
        f.write(Path(__file__).with_name('speed.js').read_text(encoding='utf-8'))
        f.write('(' + json.dumps(spec) + ');\n')
    data['inject_js_end'] = script
    (output / 'package.json').write_text(json.dumps(data), encoding='utf-8')
    return output


def backup(root, data, prefix='cheat-backup-'):
    """Copy standard saves only on explicit request. Fail closed on linked paths."""
    import os
    import re
    import shutil
    import stat
    import tempfile
    from pathlib import Path
    root = Path(root).resolve(strict=True)
    data = Path(data).resolve()
    if root == data or root in data.parents:
        raise ValueError('backup inside project')
    pattern = re.compile(r'(?:save\d+\.(?:lsd|rxdata|rvdata2?)|(?:file\d+|global|config)\.(?:rpgsave|rmmzsave))', re.I)
    files = []
    for rel in ('.', 'Save', 'save', 'www/save'):
        folder = root / rel
        if folder.resolve() != folder:
            raise ValueError(f'linked save path: {rel}')
        if not folder.is_dir():
            continue
        for source in folder.iterdir():
            if pattern.fullmatch(source.name):
                if not stat.S_ISREG(source.lstat().st_mode):
                    raise ValueError(f'not a regular file: {source}')
                files.append(source)
    if not files:
        return None
    with tempfile.TemporaryDirectory(dir=data) as temp:
        stage = Path(temp) / 'saves'
        for source in files:
            dest = stage / source.relative_to(root)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as reader:
                with dest.open('xb') as writer:
                    shutil.copyfileobj(reader, writer)
        result = Path(tempfile.mkdtemp(dir=data, prefix=prefix))
        return stage.rename(result / 'saves')
