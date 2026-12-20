"""Render a single pass. Do not replace assets or pass module paths to a shell."""
import shutil
import tempfile
import wave
from pathlib import Path
from . import movies

EXT = {'mod', 'xm', 'it', 's3m'}
LIMIT = 900


def available(ffmpeg):
    tools = {}
    if ffmpeg:
        result = movies._run([str(ffmpeg), '-hide_banner', '-demuxers'], 8)
        if result and not result.returncode and any('libopenmpt' in line.split() for line in result.stdout.splitlines()):
            tools['ffmpeg'] = str(ffmpeg)
    for name in ('openmpt123', 'xmp'):
        path = shutil.which(name)
        if path:
            tools[name] = path
    return tools


def valid(path):
    try:
        with wave.open(str(path), 'rb') as f:
            n = f.getnframes()
            if not (f.getsampwidth() == 2 and f.getnchannels() == 2 and f.getframerate() == 44100
                    and 0 < n < LIMIT * 44100):
                return False
            f.setpos(n-1)
            return len(f.readframes(1)) == 4
    except (OSError, EOFError, wave.Error):
        return False


def render(path, cache, key, tools, log):
    target = cache / f'rpgl_tracker1_{key}.wav'
    if valid(target):
        log(f'tracker: cache {path.name}')
        return target
    if path.stat().st_size > 32 * 1024**2 or shutil.disk_usage(cache).free < 180 * 1024**2:
        log(f'tracker: {path}: excede 32 MiB ou menos de 180 MiB livres')
        return
    for name, exe in tools.items():
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            dest = Path(tmp) / 'track.wav'
            src, out, limit = str(path), str(dest), str(LIMIT)
            args = {
                'ffmpeg': ['-nostdin', '-v', 'error', '-xerror', '-protocol_whitelist', 'file',
                           '-f', 'libopenmpt', '-i', src, '-map', '0:a:0', '-map_metadata', '-1',
                           '-t', limit, '-ac', '2', '-ar', '44100', '-c:a', 'pcm_s16le', out],
                'openmpt123': ['--batch', '--no-float', '--repeat', '0', '--end-time', limit,
                               '--channels', '2', '--samplerate', '44100', '-o', out, src],
                'xmp': ['-f', '44100', '-t', limit, '-o', out, src],
            }[name]
            result = movies._run([exe, *args], 90)
            if result and not result.returncode and valid(dest):
                dest.replace(target)
                log(f'tracker: {name} {path} -> {target}')
                return target
            log(f'tracker: {name}: {path}: falha, PCM inválido ou >= {LIMIT}s: '
                f'{result.stderr[:180] if result else "timeout ou erro de execução"!r}')
    log(f'tracker: mantendo {path}; teste reprodução nativa ou sudo pacman -S --needed ffmpeg libopenmpt')
