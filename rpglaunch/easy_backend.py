"""Local EasyRPG discovery, sandbox arguments and per-process diagnostics."""
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import config

APP = 'org.easyrpg.player'


@dataclass(frozen=True)
class Flatpak:
    executable: str
    version: str

    def __str__(self):
        return f'{self.executable} run {APP}'


def query(argv):
    try:
        result = subprocess.run(argv, capture_output=True, timeout=4,
                                env={**os.environ, 'LC_ALL': 'C'},
                                encoding='utf8', errors='replace')
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode == 0:
        return result.stdout or result.stderr


def installed():
    tool = shutil.which('flatpak')
    if tool:
        tool = os.path.abspath(tool)
        info = query([tool, 'info', APP])
        if info is not None:
            match = re.search(r'^\s*Version:[ \t]*(\S+)', info, re.M)
            return Flatpak(tool, match[1] if match else 'versão desconhecida')


def mode(cfg):
    return cfg.get('easyrpg', {}).get('backend', 'auto')


def select(native, cfg):
    preference = mode(cfg)
    if preference == 'system' or (preference == 'auto' and native):
        return native
    if preference in ('auto', 'flatpak'):
        return installed()
    return None


def describe(player, cfg):
    if not player:
        return f'indisponível (backend={mode(cfg)}; opções: auto, system, flatpak)'
    if isinstance(player, Flatpak):
        return f'flatpak · {APP} · {player.version}'
    text = query([str(player), '--version']) or ''
    version = re.search(r'\d+(?:\.\d+)+', text)
    return 'system · ' + (version[0] if version else 'versão desconhecida')


def sandbox(player, game, cfg, env, sf, encoding):
    game = Path(game).resolve()
    project = Path(cfg.get('_project') or game).resolve()
    argv = [player.executable, 'run']
    notes = ['EasyRPG Flatpak']

    def share(path, writable=False):
        if path in (Path('/'), Path.home()) or ':' in str(path):
            raise ValueError(f'caminho inadequado para o sandbox: {path}')
        flag = f'--filesystem={path}' + ('' if writable else ':ro')
        if flag not in argv:
            argv.append(flag)

    share(game, True)
    if project != game:
        share(project)
        # audio.project links to both the originals and the PCM cache.
        share((config.CACHE_DIR / 'audio/v1').resolve())
    for name in ('RPG2K_RTP_PATH', 'RPG2K3_RTP_PATH', 'RPG_RTP_PATH'):
        if not env.get(name):
            continue
        paths = []
        for raw in env[name].split(os.pathsep):
            if not raw:
                continue
            path = Path(raw).expanduser().resolve()
            if not path.is_dir() or path.is_relative_to('/usr'):
                notes.append(f'{name}: {path} inacessível; use um RTP na home')
                continue
            if path != game:
                share(path)
            paths.append(str(path))
        env[name] = os.pathsep.join(paths)
        argv.append(f'--env={name}={env[name]}')
    args = ['--project-path', str(project), '--save-path', str(game)]
    if encoding.isdecimal():
        args.extend(['--encoding', encoding])
    if not sf and not (game / 'easyrpg.soundfont').is_file():
        sf = env.get('SDL_SOUNDFONTS', '').split(os.pathsep)[0]
    if sf:
        font = Path(sf).expanduser().resolve()
        if font.is_relative_to('/usr') or not font.is_file():
            notes.append(f'SF2 {font} indisponível; copie para ~/.local/share/soundfonts/ e ajuste soundfont')
            argv.append('--unset-env=SDL_SOUNDFONTS')
        else:
            share(font)
            args.extend(['--soundfont', str(font)])
    return [*argv, APP, *args], '; '.join(notes)


WARNING = re.compile(rb'Warning:\s*Sound\s+.*?:\s*Format not supported', re.I)


def monitor(proc, fh, gid, log):
    # Drain before wait. Never attribute a concurrent game's messages to this one.
    count = 0
    with proc.stdout as stream:
        for line in iter(lambda: stream.readline(65536), b''):
            fh.buffer.write(line)
            fh.flush()
            if WARNING.search(line):
                count += 1
                if count == 3 and installed():
                    message = (f'[{gid}] EasyRPG system: 3 falhas de som. '
                               f'Teste "backend": "flatpak" em easyrpg ({config.CONFIG_FILE}). '
                               'Nenhuma troca automática.')
                    log(message)
                    if sys.stderr is not None:
                        try:
                            print(message, file=sys.stderr)
                        except (OSError, UnicodeError):
                            pass
