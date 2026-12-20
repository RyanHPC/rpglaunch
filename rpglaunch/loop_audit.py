"""Read-only Ogg Vorbis metadata audit; no FMOD unit inference."""
import argparse
import json
import os
import re
from pathlib import Path

from .script_pack import sections


def expectations(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'chave duplicada: {key!r}')
            result[key] = value
        return result

    data = json.loads(path.read_text(encoding='utf8'), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError('esperado objeto JSON por caminho relativo')
    for key, pair in data.items():
        if not (isinstance(pair, list) and len(pair) == 2 and
                all(type(n) is int and n > 0 for n in pair)):
            raise ValueError(f'{key!r}: esperado [início, comprimento] em frames positivos')
    return data


def inspect(tags, info, expected=None):
    # Mutagen's dict lookup ignores case; iteration retains original keys.
    fields = [(k, v) for k, v in tags if k.upper().startswith('LOOP')]
    row = dict(tags=fields, rate=info.sample_rate, channels=info.channels,
               frames=round(info.sample_rate * info.length))
    pair = []
    for key in ('LOOPSTART', 'LOOPLENGTH'):
        values = [v for k, v in fields if k == key]
        if len(values) != 1 or not re.fullmatch('[0-9]{1,10}', values[0]):
            return dict(row, status=f'{key}: ausente, duplicado ou não canônico')
        pair.append(int(values[0]))
    if not all(pair) or sum(pair) > row['frames'] or info.channels not in (1, 2):
        return dict(row, status='zero, fora da duração estimada ou canais incompatíveis')
    if expected is not None:
        row['expected'] = expected
        row['matches'] = expected == pair
    return dict(row, status='par plausível; reprodução não testada', points=pair)


def audit(root, expected):
    from mutagen import MutagenError
    from mutagen.oggvorbis import OggVorbis
    missing = set(expected)

    def fail(exc):
        raise exc

    for folder, dirs, files in os.walk(root, onerror=fail):
        dirs.sort()
        for name in sorted(files):
            path = Path(folder) / name
            if path.suffix.lower() not in ('.ogg', '.oga') or path.is_symlink() or not path.is_file():
                continue
            key = path.relative_to(root).as_posix()
            missing.discard(key)
            try:
                with path.open('rb') as stream:
                    audio = OggVorbis(stream)
                    row = inspect(audio.tags or [], audio.info, expected.get(key))
            except (MutagenError, OSError, ValueError, OverflowError, ZeroDivisionError) as exc:
                row = dict(status='leitura inconclusiva', error=str(exc))
            yield dict(path=key, **row)
    for key in sorted(missing):
        yield dict(path=key, status='não encontrado na varredura')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('audio', type=Path)
    parser.add_argument('--expected', type=Path, help='JSON caminho relativo -> [start, length] em frames')
    parser.add_argument('--scripts', type=Path, help='mostrar pistas textuais sem executar Ruby')
    args = parser.parse_args()
    try:
        expected = expectations(args.expected) if args.expected else {}
        if args.scripts:
            for index, title, src in sections(args.scripts):
                for line, text in enumerate(src.splitlines(), 1):
                    if re.search(r'LOOP_TABLE|loop_?points?|TIMEUNIT|FModEx\.', text, re.I):
                        print(json.dumps(dict(script=index, title=title, line=line, source=text)))
        for row in audit(args.audio, expected):
            print(json.dumps(row))
    except ImportError:
        parser.error('instale python3-mutagen para inspecionar Vorbis')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
