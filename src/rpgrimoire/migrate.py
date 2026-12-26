"""One-time move of the user's folders from the old name, "rpglaunch".

Every step is a rename inside the same parent folder: no file is copied,
deleted or overwritten. A relative link is left under the old name, so paths
stored elsewhere (wineprefix registry, scripts, shortcuts) keep working.

* The new folder does not exist: the old one is renamed.
* Both exist: only what the new one lacks is moved. Two different files of the
  same name in the settings or data folders stop the whole migration.
* Anything fails: what was done is undone and the old folders stay in use.
* The process dies halfway: the next start finishes the job.
"""
import contextlib
import fcntl
import filecmp
import json
import os
import re
import stat
import time
from pathlib import Path

from . import config, library

OLD = 'rpglaunch'
PENDING = '.migrating-from-rpglaunch'   # present while a folder is being moved
DONE = '.migrated-from-rpglaunch'       # moved, and stored paths updated
ASIDE = OLD + '.before-rename'          # duplicates that stayed behind
KINDS = ('config', 'data', 'state', 'cache')
PRECIOUS = ('config', 'data')           # cannot be regenerated
# Regenerated at will: never a reason to stop.
GENERATED = ('nwjs-mv/fonts.conf',)


def _folders():
    """[(kinds, old, new)], once per distinct folder."""
    found = {}
    for kind in KINDS:
        new = getattr(config, kind.upper() + '_DIR')
        # Anything not named after the program was redirected on purpose.
        if new.name == config.APP:
            found.setdefault(new, []).append(kind)
    return [(kinds, new.parent / OLD, new) for new, kinds in found.items()]


def _same(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _state(old, new):
    """'none', 'done', 'finish' (moved, not wrapped up), 'move' or 'broken'."""
    if not os.path.lexists(old):
        return 'finish' if os.path.exists(new / PENDING) else 'none'
    if old.is_symlink() and not old.exists() and os.readlink(old) == new.name:
        return 'none'       # our own link, left over after the data was deleted
    if os.path.exists(new / DONE):
        return 'done'
    if _same(old, new):
        return 'finish'
    return 'move' if old.is_dir() else 'broken'


def _real_dir(path):
    return path.is_dir() and not path.is_symlink()


def _conflicts(old, new, rel=''):
    """Names, relative to the folder, that exist on both sides and differ."""
    for name in sorted(os.listdir(old)):
        here = rel + name
        src, dst = old / name, new / name
        if (name in (PENDING, DONE) or name.endswith('.lock') or name == '__pycache__'
                or here in GENERATED or not os.path.lexists(dst)):
            continue
        if _real_dir(src) and _real_dir(dst):
            yield from _conflicts(src, dst, here + '/')
        elif src.is_symlink() or dst.is_symlink():
            if not (src.is_symlink() and dst.is_symlink() and os.readlink(src) == os.readlink(dst)):
                yield here
        elif not (stat.S_ISREG(src.stat().st_mode) and stat.S_ISREG(dst.stat().st_mode)
                  and filecmp.cmp(src, dst, shallow=False)):
            yield here


class _Journal:
    """Renames and links, remembered so that they can be undone."""

    def __init__(self):
        self.undo = []

    def rename(self, src, dst):
        if os.path.lexists(dst):        # os.rename would replace a file
            raise FileExistsError(17, 'refusing to overwrite', str(dst))
        os.rename(src, dst)
        self.undo.append(lambda: os.rename(dst, src))

    def link(self, path, target):
        os.symlink(target, path)
        self.undo.append(lambda: os.unlink(path))

    def mark(self, path):
        if not os.path.lexists(path):
            path.touch()
            self.undo.append(path.unlink)

    def rmdir(self, path):
        """Only ever an empty folder."""
        mode = stat.S_IMODE(path.stat().st_mode)
        os.rmdir(path)

        def restore():
            os.mkdir(path)
            os.chmod(path, mode)
        self.undo.append(restore)

    def rollback(self):
        failed = []
        for step in reversed(self.undo):
            try:
                step()
            except OSError as exc:
                failed.append(str(exc))
        self.undo = []
        return failed


def _merge(old, new, journal):
    for name in sorted(os.listdir(old)):
        src, dst = old / name, new / name
        if not os.path.lexists(dst):
            journal.rename(src, dst)
        elif _real_dir(src) and _real_dir(dst):
            _merge(src, dst, journal)
            if not os.listdir(src):
                journal.rmdir(src)


def _aside(old):
    path, n = old.parent / ASIDE, 1
    while os.path.lexists(path):
        n += 1
        path = old.parent / f'{ASIDE}-{n}'
    return path


def _move(old, new, journal):
    if not os.path.lexists(new):
        journal.mark(old / PENDING)
        journal.rename(old, new)
    else:
        journal.mark(new / PENDING)
        _merge(old, new, journal)
        if _real_dir(old) and not os.listdir(old):
            journal.rmdir(old)
        else:
            journal.rename(old, _aside(old))    # identical or expendable copies
    journal.link(old, new.name)


def _problem(kinds, old, new, state):
    """Why this folder must not be moved, or ""."""
    if state == 'broken':
        return f'{old} is not a folder that can be opened (a link to a disk that is not mounted?)'
    if not os.path.lexists(new):
        return ''
    if not new.is_dir():
        return f'{new} exists and is not a folder'
    if any(k in PRECIOUS for k in kinds):
        clash = list(_conflicts(old, new))
        if clash:
            shown = ', '.join(clash[:5]) + (f' and {len(clash) - 5} more' if len(clash) > 5 else '')
            return (f'{old} and {new} both hold different versions of: {shown}. '
                    'Move the version you do not want somewhere else and start again')
    return ''


# ---- paths stored in the user's files --------------------------------------

def _roots(folders):
    home = str(Path.home())
    pairs = []
    for _, old, new in folders:
        pairs.append((str(old), str(new)))
        if str(old).startswith(home + '/'):
            pairs.append(('~' + str(old)[len(home):], '~' + str(new)[len(home):]))
    return pairs


def _repath(value, roots):
    """`value` with every stored path below an old folder pointing to the new."""
    if isinstance(value, str):
        for old, new in roots:
            value = re.sub(r'(?<![^:;="\'\s])' + re.escape(old) + r'(?![^/:;"\'\s])',
                           lambda _: new, value)
        return value
    if isinstance(value, list):
        return [_repath(v, roots) for v in value]
    if isinstance(value, dict):
        return {k: _repath(v, roots) for k, v in value.items()}
    return value


def _read_json(path):
    """The parsed file, or None when it is absent or not JSON (the program's
    own loaders report that and keep a copy)."""
    try:
        return json.loads(path.read_text(encoding='utf-8-sig', errors='surrogateescape'))
    except FileNotFoundError:
        return None
    except (ValueError, RecursionError):
        return None


def _write_json(path, data):
    """Replace `path` atomically, keeping the previous bytes beside it."""
    backup = path.with_name(path.name + '.before-rename')
    if not os.path.lexists(backup):
        config.atomic(backup, path.read_bytes())
    config.atomic(config.writable_target(path), json.dumps(
        data, indent=2, ensure_ascii=False).encode('utf-8', 'surrogateescape'))


def _rename_if_free(src, dst):
    if os.path.lexists(src) and not os.path.lexists(dst):
        os.rename(src, dst)
        return True
    return False


def _rekey(row, old_gid, new_gid):
    """A game stored inside our own folders gets the id of its new path."""
    for folder in ('appdata', 'nwjs-mv-profiles'):
        _rename_if_free(config.DATA_DIR / folder / old_gid, config.DATA_DIR / folder / new_gid)
    cover = row.get('cover')
    if isinstance(cover, str) and Path(cover).parent == config.COVER_DIR and Path(cover).stem == old_gid:
        target = config.COVER_DIR / (new_gid + Path(cover).suffix)
        if _rename_if_free(Path(cover), target):
            row['cover'] = str(target)
    row['gid'] = new_gid


def _update_paths(folders):
    roots = _roots(folders)
    renamed = {}
    for name in ('library.json', 'ignored.json'):
        path = config.LIBRARY_FILE.with_name(name)
        data = _read_json(path)
        if not isinstance(data, dict) or not isinstance(data.get('games'), list):
            continue
        changed = False
        for row in data['games']:
            if not isinstance(row, dict):
                continue
            for key in ('cover', 'path'):     # _rekey needs the new cover path
                value = row.get(key)
                new = _repath(value, roots)
                if new != value:
                    row[key], changed = new, True
                    if key == 'path' and isinstance(row.get('gid'), str):
                        gid = library.make_gid(new)
                        if gid != row['gid'] and '/' not in row['gid']:
                            renamed[row['gid']] = gid
                            _rekey(row, row['gid'], gid)
        if changed:
            _write_json(path, data)
    data = _read_json(config.CONFIG_FILE)
    if isinstance(data, dict):
        new = _repath(data, roots)
        profiles = new.get('profiles')
        if isinstance(profiles, dict):
            for old_gid, gid in renamed.items():
                if old_gid in profiles and gid not in profiles:
                    profiles[gid] = profiles.pop(old_gid)
        if new != data:
            _write_json(config.CONFIG_FILE, new)


def _rename_files():
    """Files inside the folders that carried the old name."""
    for suffix in ('.log', '.log.1'):
        _rename_if_free(config.STATE_DIR / (OLD + suffix), config.STATE_DIR / (config.APP + suffix))
    for item in (config.CACHE_DIR / 'audio' / 'v1').glob('rpgl_*'):
        _rename_if_free(item, item.with_name(config.APP + item.name[4:]))


# ---- entry point ------------------------------------------------------------

def _log(message):
    try:
        config.STATE_DIR.mkdir(parents=True, exist_ok=True)
        with config.LOG_FILE.open('a', encoding='utf-8', errors='backslashreplace') as log:
            log.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")} {message}\n')
    except OSError:
        pass

@contextlib.contextmanager
def _lock(folder):
    """Two programs starting together take turns. No lock file is created."""
    fd = None
    try:
        fd = os.open(folder, os.O_RDONLY)
        fcntl.flock(fd, fcntl.LOCK_EX)
    except OSError:
        pass
    try:
        yield
    finally:
        if fd is not None:
            os.close(fd)


def _keep_old(pending):
    """Point the program at the folders that could not be moved."""
    dirs = {k: getattr(config, k.upper() + '_DIR') for k in KINDS}
    log_name = config.APP + '.log'
    for kinds, old, _ in pending:
        for kind in kinds:
            dirs[kind] = old
            if kind == 'state':
                log_name = OLD + '.log'
    config.use_dirs(*(dirs[k] for k in KINDS), log_name)


def run():
    """Move the old folders if that is still to be done.

    Returns (notes, warnings) to show the user. Must run before anything reads
    the folders: when the move fails they are pointed back at the old names.
    """
    folders = _folders()
    notes, warnings = [], []
    if not any(os.path.lexists(old) or os.path.exists(new / PENDING) for _, old, new in folders):
        return notes, warnings
    with _lock(config.CONFIG_DIR.parent):
        states = [(kinds, old, new, _state(old, new)) for kinds, old, new in folders]
        for kinds, old, new, state in states:
            if (state == 'done' and any(k in PRECIOUS for k in kinds) and _real_dir(old)
                    and not _same(old, new)):
                warnings.append(f'{old} exists again and is ignored: {new} is in use. '
                                'Check what it holds, then move it elsewhere')
        pending = [(kinds, old, new) for kinds, old, new, state in states
                   if state in ('move', 'broken')]
        journal = _Journal()
        try:
            problems = [p for kinds, old, new, state in states if state in ('move', 'broken')
                        for p in [_problem(kinds, old, new, state)] if p]
            if not problems:
                for kinds, old, new in pending:
                    _move(old, new, journal)
        except OSError as exc:
            problems = [str(exc)]
        except BaseException:           # Ctrl+C: leave things as they were
            journal.rollback()
            raise
        if problems:
            failed = journal.rollback()
            _keep_old(pending)
            warnings.append('your data was not moved from "rpglaunch" to "rpgrimoire" and the old '
                            'folders are still in use. ' + '; '.join(problems))
            if failed:
                warnings.append('some steps could not be undone: ' + '; '.join(failed))
            return notes, warnings
        unfinished = [(kinds, old, new) for kinds, old, new, state in states
                      if state in ('move', 'finish')]
        if not unfinished:
            return notes, warnings
        try:
            for _, old, new in unfinished:
                if not os.path.lexists(old):        # interrupted before the link
                    os.symlink(new.name, old)
            _update_paths(folders)
            _rename_files()
            for _, _, new in unfinished:
                if os.path.exists(new / PENDING):
                    os.replace(new / PENDING, new / DONE)
                else:
                    (new / DONE).touch()
        except Exception as exc:        # the links keep the old paths working
            warnings.append(f'your data was moved to the "rpgrimoire" folders, but finishing '
                            f'touches failed ({exc}); they are retried at the next start')
            return notes, warnings
        notes.append('your data was moved from "rpglaunch" to "rpgrimoire": '
                     + ', '.join(str(new) for _, _, new in unfinished)
                     + '. Nothing was deleted; the old names are now links')
        _log(notes[-1])
    return notes, warnings
