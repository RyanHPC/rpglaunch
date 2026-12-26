"""Read only the recent part of this launch, including zero-status RGSS errors."""
import re
import sys
from . import config


ERROR = re.compile(
    rb'Failed loading\s+(?:[^:\r\n]*?\.dll\b|(?:user32|kernel32|gdi32|'
    rb'winmm|shell32|advapi32|fmod(?:ex)?)(?=[:\s]|$))|'
    rb'\[rpgrimoire\] unsupported |Unsupported user32!|'
    rb'uninitialized constant [^\r\n]*?FMod|undefined method [^\r\n]*?FMod',
    re.I)


def diagnose(start, gid, log):
    try:
        with config.LOG_FILE.open('rb') as stream:
            stream.seek(max(start, stream.seek(0, 2) - 524288))
            data = stream.read(524288)
    except OSError:
        return
    hints = [
        (rb'format not supported|SDL_sound|unsupported audio', f'run ./rpgrimoire audio-check {gid}; check audio.force'),
        (rb'ALC_INVALID|OpenAL.*(?:error|fail)|AL lib:.*error', 'check OpenAL and PipeWire output; conversion cannot fix the device'),
        (rb'SyntaxError|ArgumentError|NoMethodError|NameError|undefined method|uninitialized constant', 'incompatible Ruby script or missing dependency; check the section and line in the log'),
        (rb'No such file|ENOENT|File not found|[a-z]:\\|%APPDATA%', 'check RTP, path case, Windows paths and save directory'),
        (rb'invalid byte sequence|Encoding::|incompatible character encodings', 'check Shift-JIS/CP932 and extracted names'),
        (rb'font.*(?:missing|not found|failed)', 'check Fonts/ and mkxp.font_sub'),
    ]
    for pattern, hint in hints:
        if re.search(pattern, data, re.I):
            log(f'[{gid}] mkxp-z: {hint}')
    match = ERROR.search(data)
    if not match:
        return
    detail = data[match.start():].splitlines()[0][:768].decode('utf8', 'replace')
    message = (f'[{gid}] mkxp-z: possible Windows dependency: {detail!r}. '
               f'Check ./rpgrimoire diagnose {gid} (if indexed). Only if the dependency is essential: ./rpgrimoire run {gid} --runner wine')
    log(message)
    if sys.stderr is not None:
        try:
            print(message, file=sys.stderr)
        except (OSError, UnicodeError):
            pass
