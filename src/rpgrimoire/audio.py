"""Loose audio assets only. No original is ever opened for writing."""
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import unicodedata
from collections import Counter
from pathlib import Path

from . import trackers, config, detect, movies, provision, runners

EXT = set('wav wave mp3 ogg oga opus flac wma aac m4a mid midi mod it s3m xm rpgmvo rpgmvm ogg_ m4a_'.split())
FORMATS = 'wav,mp3,ogg,flac,asf,aac,mov,mp4,m4a,3gp,3g2,mj2'
INPUT = ['-v', 'error', '-protocol_whitelist', 'file', '-format_whitelist', FORMATS]


STALE_TEMP = 3600       # ffmpeg is limited to 300 s, so an hour-old scratch folder is dead
STALE_SESSION = 86400   # only for sessions that carry no owner marker
OWNER = '.rpgrimoire-owner'
CODEC = re.compile(r'[a-z0-9_]+(?: multichannel| with unusual header)?')


def usable_name(rel):
    """False for names that cannot travel through map.tsv or the log intact.

    str.isprintable() also rejects every space separator except U+0020, which
    would drop names with a full-width space (U+3000) or NBSP; those are
    ordinary and valid in Japanese asset names."""
    return '\\' not in rel and all(c.isprintable() or unicodedata.category(c) == 'Zs' for c in rel)


def _same(name):
    return unicodedata.normalize('NFC', str(name).replace('\\', '/').removeprefix('./')).casefold()


def cached_codec(record):
    """Codec stored by an earlier probe, or '' when absent or damaged."""
    try:
        text = record.read_text(encoding='utf8')
    except (OSError, ValueError):
        return ''
    return text if CODEC.fullmatch(text) else ''


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def sweep(root, now=None):
    """Delete scratch folders left behind by a killed launcher or converter.

    Never touches anything a running process may still use: converter scratch
    folders must be an hour old, and a session folder is removed only when the
    process that owns it is gone (or, without an owner marker, after a day)."""
    now = time.time() if now is None else now
    removed = []
    folders = [(item, STALE_TEMP) for item in (root / 'audio' / 'v1').glob('tmp*')]
    folders += [(item, None) for item in root.glob('session-*')]
    for item, age in folders:
        try:
            if item.is_symlink() or not item.is_dir():
                continue
            if age is None:
                try:
                    stale = not _alive(int((item / OWNER).read_text()))
                except (OSError, ValueError):
                    stale = now - item.stat().st_mtime > STALE_SESSION
            else:
                stale = now - item.stat().st_mtime > age
            if stale:
                shutil.rmtree(item, ignore_errors=True)
                removed.append(item.name)
        except OSError:
            continue
    return removed


def files(root, runner):
    for folder, dirs, names in os.walk(root):
        base = Path(folder)
        rel = base.relative_to(root)
        parts = [s.lower() for s in rel.parts]
        if runner == runners.EASYRPG:
            roots = {'sound', 'music'}
        elif runner == runners.MKXPZ:
            roots = {'audio'}
        else:
            roots = {'music', 'sound', 'audio', 'www'}
        if not parts or parts == ['www']:
            dirs[:] = [d for d in dirs if d.lower() in (roots if not parts else {'audio'})]
            continue
        for name in sorted(names):
            path = base / name
            if (path.suffix[1:].lower() in EXT or not path.suffix) and not path.is_symlink() and path.is_file():
                yield path


def probe(path, tool):
    # Avoid hundreds of processes for ordinary SE WAV files.
    with path.open('rb') as f:
        h = f.read(64)
    if h.startswith(b'OggS') and h[26:27] == b'\x01':
        if h[28:35] == b'\x01vorbis' and h[39:40] in (b'\x01', b'\x02'):
            return 'vorbis'
        if h[28:36] == b'OpusHead' and h[37:38] in (b'\x01', b'\x02'):
            return 'opus'
    if len(h) >= 36 and h[:4] == b'RIFF' and h[8:16] == b'WAVEfmt ':
        tag = int.from_bytes(h[20:22], 'little')
        channels = int.from_bytes(h[22:24], 'little')
        if tag == 1 and channels in (1, 2) and h[34:36] in (b'\x08\0', b'\x10\0'):
            return 'pcm_s16le' if h[34] == 16 else 'pcm_u8'
        if tag in (2, 17):
            return 'adpcm_ms' if tag == 2 else 'adpcm_ima_wav'
    if not tool:
        return ''
    result = movies._run([str(tool), *INPUT, '-select_streams', 'a:0', '-show_entries',
                          'stream=codec_name,channels', '-of', 'json', str(path)], 15)
    if result and not result.returncode:
        try:
            stream = json.loads(result.stdout)['streams'][0]
            codec = stream['codec_name']
            if codec == 'mp3' and not (h.startswith(b'ID3') or
                                       (len(h) > 1 and h[0] == 255 and h[1] & 224 == 224)):
                return 'mp3 with unusual header'
            return codec + (' multichannel' if stream.get('channels', 0) > 2 else '')
        except (KeyError, IndexError, TypeError, ValueError):
            pass
    return ''


def classify(ext, codec, runner):
    if not codec:
        return False, 'inconclusive: missing ffprobe, invalid file or unavailable decoder'
    expected = {'wav': ('pcm_u8', 'pcm_s16le'), 'mp3': ('mp3',), 'ogg': ('vorbis',)}
    if runner == runners.EASYRPG:
        expected.update(opus=('opus',), oga=('opus', 'vorbis'), ogg=('opus', 'vorbis'))
    if runner in (runners.NWJS, runners.NWJS_MV):
        expected.update(m4a=('aac',), ogg=('vorbis', 'opus'))
    if runner == runners.WINE:
        return False, codec + ': support depends on the Wine prefix codecs'
    risk = codec not in expected.get(ext, ())
    return risk, codec + (': possible codec, extension or channel mismatch' if risk else ': common format; build-dependent')


def convert(path, cache, key, tool, log):
    target = cache / ('rpgrimoire_' + key + '.wav')
    if target.is_file() and target.stat().st_size > 44:
        log(f'audio: cache {path} -> {target}')
        return target
    if tool:
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            out = Path(tmp) / 'out.wav'
            result = movies._run([str(tool), '-nostdin', '-xerror', *INPUT, '-i', str(path),
                                  '-map', '0:a:0', '-map_metadata', '-1', '-ac', '2', '-ar', '44100',
                                  '-c:a', 'pcm_s16le', str(out)], 300)
            if result and not result.returncode and out.is_file() and out.stat().st_size > 44:
                out.replace(target)
                log(f'audio: PCM {path} -> {target}')
                return target
            if result:
                log(f'audio: ffmpeg: {result.stderr[:240]!r}')
    log(f'audio: ffmpeg unavailable or failed: keeping {path}')


def project(root, view, replacements, aliases=None):
    # EasyRPG may classify a directory symlink as a regular file.
    if view.is_relative_to(root):
        raise ValueError('cache inside the project')
    view.mkdir()
    for child in root.iterdir():
        dest = view / child.name
        if child in replacements:
            dest.with_suffix('.wav').symlink_to(replacements[child])
        elif not child.is_symlink() and child.is_dir():
            project(child, dest, replacements, aliases)
        else:
            dest.symlink_to(child)
        if aliases and child in aliases:
            link = view / aliases[child]
            if child in replacements:
                link = link.with_suffix('.wav')
            link.symlink_to(replacements.get(child, child))


def scan(root, engine, runner, cfg, log, session=None):
    checking = session is None
    opts = cfg.get('audio', {})
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError(f'directory not found: {root}')
    sf = runners.soundfont(cfg, root if runner == runners.EASYRPG else None)
    if runner in (runners.EASYRPG, runners.MKXPZ):
        log(f'audio: SF2={sf or "none selected; check MIDI/FluidSynth or player settings"}')
        note = runners.soundfont_problem(cfg)
        if note:
            log(f'audio: warning: {note}')
        key = engine if engine in detect.LCF_ENGINES else engine.removeprefix('rm')
        if not provision.rtp_dirs().get(key):
            log('launcher could not find RTP; check external resources and environment variables *_RTP_PATH')
    aliases = {}
    # Detects CP437-misdecoded CP932 basenames by default (the GUI cannot
    # pass a flag). Non-destructive: only temporary overlay symlinks. Set
    # "easyrpg": {"fix_asset_names": false} to disable.
    if not checking and runner == runners.EASYRPG and \
            cfg.get('easyrpg', {}).get('fix_asset_names', True):
        from . import asset_names
        aliases = asset_names.inspect(root, log)
    if not checking and (not opts.get('convert', True) or runner not in (runners.EASYRPG, runners.MKXPZ)):
        if not aliases:
            return {}
    paths = sorted(files(root, runner)) if checking or opts.get('convert', True) else []
    stems = Counter(str(p.with_suffix('')).casefold() for p in paths)
    probe_tool = provision.which('ffprobe', cfg)
    tool = provision.which('ffmpeg', cfg)
    if checking:
        log(f'runner={runner}; files={len(paths)}; ffprobe={probe_tool}; ffmpeg={tool}')
    cache = config.CACHE_DIR / 'audio' / 'v1'
    if not checking:
        cache.mkdir(parents=True, exist_ok=True)
    replacements = {}
    wanted = {_same(n) for n in opts.get('force') or []}
    for name in sorted(wanted - {_same(p.relative_to(root)) for p in paths}):
        log(f'audio: force: no audio file matches {name!r}')
    mode = opts.get('trackers', 'auto')
    tools = None
    for path in paths:
        rel = str(path.relative_to(root))
        ext = path.suffix[1:].lower()
        if not usable_name(rel):
            log(f'audio: invalid name or ambiguous encoding (Shift-JIS?): {ascii(rel)}')
            continue
        if stems[str(path.with_suffix('')).casefold()] > 1:
            log(f'audio: ambiguous extensionless references; preserved: {rel}')
            continue
        tracker = ext in trackers.EXT
        if tracker:
            if runner != runners.MKXPZ or mode == 'native' or not opts.get('convert', True):
                log(f'{rel}: tracker; native support depends on the build')
                continue
            if tools is None:
                tools = trackers.available(tool)
                if mode != 'auto':
                    tools = {k: v for k, v in tools.items() if k == mode}
                log(f'trackers: {list(tools) or "no decoder; sudo pacman -S --needed ffmpeg libopenmpt"}; '
                    'first run may take time; WAV repeats from the start without internal loops')
            if checking:
                log(f'{rel}: tracker; configured conversion: {mode}')
                continue
        if ext in ('mid', 'midi', 'ogg_', 'm4a_', 'rpgmvo', 'rpgmvm'):
            if checking:
                log(f'{rel}: MIDI/SF2' if ext in ('mid', 'midi') else f'{rel}: protected media; not converted')
            continue
        try:
            stat = path.stat()
            key = hashlib.sha256(os.fsencode(path) + f':{stat.st_size}:{stat.st_mtime_ns}:{stat.st_ctime_ns}'.encode()).hexdigest()
            if tracker:
                out = trackers.render(path, cache, mode + '_' + key, tools, log) if mode in ('auto', 'ffmpeg', 'openmpt123', 'xmp') else None
                if out:
                    replacements[path] = out
                elif mode not in ('auto', 'ffmpeg', 'openmpt123', 'xmp'):
                    log(f'audio.trackers invalid: {mode!r}; use auto or native')
                continue
            record = cache / (key + '.codec')
            codec = '' if checking else cached_codec(record)
            if not codec:
                codec = probe(path, probe_tool)
                if codec and not checking:
                    with tempfile.TemporaryDirectory(dir=cache) as temp:
                        tmp = Path(temp) / 'codec'
                        tmp.write_text(codec)
                        tmp.replace(record)
            risk, reason = classify(ext, codec, runner)
            forced = _same(rel) in wanted
            if checking or risk or not codec or forced:
                log(f'audio: {rel}: {reason}' + ('; forced conversion' if forced else ''))
            if not checking and (risk or forced):
                out = convert(path, cache, key, tool, log)
                if out:
                    replacements[path] = out
        except OSError as exc:
            log(f'audio: {rel}: {exc}')
    if not replacements and not aliases:
        return {}
    if runner == runners.EASYRPG:
        view = session / 'project'
        project(root, view, replacements, aliases)
        return {'_project': view}
    # Mount only the converted WAVs; original game assets precede RTP in mkxp-z.
    with (session / 'map.tsv').open('w', encoding='utf8') as mapping:
        for path, wav in replacements.items():
            try:
                os.link(wav, session / wav.name)
            except OSError:
                # Another filesystem, or one without hard links. mkxp-z follows
                # symlinks by default (config.cpp: "allowSymlinks" is true) and
                # RPGrimoire's mkxp.json does not change that.
                (session / wav.name).symlink_to(wav)
            for ref in {path, path.with_suffix('')}:
                mapping.write(f'{ref.relative_to(root)}\t{wav.name}\n')
    return {'_audio_root': session}
