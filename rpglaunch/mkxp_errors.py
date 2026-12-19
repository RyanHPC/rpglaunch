"""Read only the recent part of this launch, including zero-status RGSS errors."""
import re
import sys
from . import config


ERROR = re.compile(
    rb'Failed loading\s+(?:[^:\r\n]*?\.dll\b|(?:user32|kernel32|gdi32|'
    rb'winmm|shell32|advapi32|fmod(?:ex)?)(?=[:\s]|$))|'
    rb'\[rpgl\] unsupported |Unsupported user32!|'
    rb'uninitialized constant [^\r\n]*?FMod|undefined method [^\r\n]*?FMod',
    re.I)


def diagnose(start, gid, log):
    try:
        with config.LOG_FILE.open('rb') as stream:
            stream.seek(max(start, stream.seek(0, 2) - 524288))
            data = stream.read(524288)
    except OSError:
        return
    match = ERROR.search(data)
    if not match:
        return
    detail = data[match.start():].splitlines()[0][:160].decode('utf8', 'replace')
    message = (f'[{gid}] mkxp-z: possível dependência Windows: {detail!r}. '
               f'Se o jogo falhou, tente: rpgl run {gid} --runner wine')
    log(message)
    if sys.stderr is not None:
        try:
            print(message, file=sys.stderr)
        except (OSError, UnicodeError):
            pass
