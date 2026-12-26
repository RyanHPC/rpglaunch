"""Static inspection; no game code or native extensions loaded."""
import configparser
from pathlib import Path
import shlex
from . import config, detect, script_pack


def local(root, rel):
    here = root
    for part in rel.replace('\\', '/').removeprefix('./').split('/'):
        if not part or part in ('.', '..') or ':' in part:
            raise ValueError(f'path is not relative: {rel!r}')
        matches = [p for p in here.iterdir() if p.name.casefold() == part.casefold()]
        if len(matches) != 1 or matches[0].is_symlink():
            raise ValueError(f'missing, ambiguous or symlink: {part!r} in {here!r}')
        here = matches[0]
    if not here.is_file():
        raise ValueError(f'not a regular file: {here!r}')
    return here


def inspect_names(game):
    from . import asset_names
    asset_names.inspect(game.path, print)


def inspect(game, cfg, show):
    root = Path(game.path).resolve()
    cmd = './rpgrimoire diagnose ' + shlex.quote(str(root))
    print(f'{game.engine} | {config.CONFIG_FILE} → profiles.{game.gid}')
    for p in sorted(root.iterdir()):
        if p.suffix.lower() in ('.dll', '.rgssad', '.rgss2a', '.rgss3a'):
            print(f'Native resource or package (not opened): {p.name!r}')
        if p.name.lower() == 'fonts' and p.is_dir() and not p.is_symlink():
            print('Fonts (file names, not families):', sorted(f.name for f in p.iterdir()))
    if game.engine in detect.LCF_ENGINES:
        print('EasyRPG: check RTP with ./rpgrimoire doctor; easyrpg.encoding="932" only for CP932. Check AVI videos manually.')
    elif game.engine not in detect.RGSS_ENGINES:
        for base in (root, root/'www'):
            if base.is_symlink():
                continue
            plugins = base/'js'/'plugins'
            if plugins.is_dir() and not plugins.parent.is_symlink() and not plugins.is_symlink():
                print('Plugins present (not necessarily active):', sorted(p.name for p in plugins.glob('*.js')))
        print('MV/MZ: check path case and .node plugin ABI. Protected media stays with the original runtime.')
    else:
        print('mkxp:', cfg.get('mkxp'))
        try:
            ini = configparser.ConfigParser(interpolation=None, strict=False)
            with local(root, 'Game.ini').open('rb') as f:
                ini.read_string(script_pack.text(f.read(65536)).lstrip('\ufeff'))
            section = next((ini[s] for s in ini.sections() if s.lower() == 'game'), {})
            print('Game.ini:', {k: section.get(k, '') for k in ('library','scripts','rtp','rtp1','rtp2','rtp3')})
            ext = ('rxdata','rvdata','rvdata2')[detect.RGSS_VERSION[game.engine]-1]
            path = local(root, section.get('scripts') or 'Data/Scripts.' + ext)
            script_pack.report(path, show)
            print(f'Numbered sections: {cmd} --show 0 (replace 0 with the desired indices)')
        except (configparser.Error, OSError, ValueError) as exc:
            print(f'Partial inspection: {exc!r}. Check [Game] Scripts, path case and original extraction. '
                  'Packages are not inspected; the preload uses runtime sections. Retry:', cmd)
            return False
    return True
