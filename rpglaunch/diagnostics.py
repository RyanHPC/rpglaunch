"""Static inspection; no game code or native extensions loaded."""
import configparser
from pathlib import Path
import shlex
from . import config, detect, script_pack


def local(root, rel):
    here = root
    for part in rel.replace('\\', '/').removeprefix('./').split('/'):
        if not part or part in ('.', '..') or ':' in part:
            raise ValueError(f'caminho não relativo: {rel!r}')
        matches = [p for p in here.iterdir() if p.name.casefold() == part.casefold()]
        if len(matches) != 1 or matches[0].is_symlink():
            raise ValueError(f'ausente, ambíguo ou link: {part!r} em {here!r}')
        here = matches[0]
    if not here.is_file():
        raise ValueError(f'não é arquivo regular: {here!r}')
    return here


def inspect_names(game):
    from . import asset_names
    asset_names.inspect(game.path, print)


def inspect(game, cfg, show):
    root = Path(game.path).resolve()
    cmd = './rpgl diagnose ' + shlex.quote(str(root))
    print(f'{game.engine} | {config.CONFIG_FILE} → profiles.{game.gid}')
    for p in sorted(root.iterdir()):
        if p.suffix.lower() in ('.dll', '.rgssad', '.rgss2a', '.rgss3a'):
            print(f'Recurso nativo ou pacote (não aberto): {p.name!r}')
        if p.name.lower() == 'fonts' and p.is_dir() and not p.is_symlink():
            print('Fontes (nomes de arquivo, não famílias):', sorted(f.name for f in p.iterdir()))
    if game.engine in detect.LCF_ENGINES:
        print('EasyRPG: confira RTP com ./rpgl doctor; easyrpg.encoding="932" só para CP932. Verifique vídeos AVI manualmente.')
    elif game.engine not in detect.RGSS_ENGINES:
        for base in (root, root/'www'):
            if base.is_symlink():
                continue
            plugins = base/'js'/'plugins'
            if plugins.is_dir() and not plugins.parent.is_symlink() and not plugins.is_symlink():
                print('Plugins presentes (não necessariamente ativos):', sorted(p.name for p in plugins.glob('*.js')))
        print('MV/MZ: confira caixa dos caminhos e ABI dos plugins .node. Mídia protegida fica com o runtime original.')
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
            print(f'Seções numeradas: {cmd} --show 0 (troque 0 pelos índices desejados)')
        except (configparser.Error, OSError, ValueError) as exc:
            print(f'Inspeção parcial: {exc!r}. Confira [Game] Scripts, caixa e extração original. '
                  'Pacotes não são inspecionados; o preload usa as seções do runtime. Repita:', cmd)
            return False
    return True
