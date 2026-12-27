"""Drafts behind the Settings and Properties screens. No Qt, no write until save.

A row is a plain dict that the screen can draw: its current value as text, what
"Automatic" currently means, and whether the person has chosen something else.
"""
import copy
import json
import re
import time
from pathlib import Path

from .. import cheats, config, detect, launcher, runners, shortcuts
from ..profiles import check_field, selected
from . import options

ENV_NAME = re.compile('[A-Za-z_][A-Za-z_0-9]*')


def tidy(path):
    """A path for display: home becomes ~."""
    home = str(Path.home())
    text = str(path)
    if text == home or text.startswith(home + '/'):
        text = '~' + text[len(home):]
    return text.encode('utf-8', 'replace').decode('utf-8')


def clean(text):
    return str(text).encode('utf-8', 'replace').decode('utf-8')


def friendly(T, exc):
    """A validation error in words a person can act on."""
    text = str(exc)
    if 'hotkeys must be distinct' in text or 'cycle_speed / hold_turbo' in text:
        return T('Two in-game keys are the same. Give each action its own key.')
    if 'args:' in text:
        return T('Extra launch options: a quote is not closed.')
    return clean(text)


class Conflict(ValueError):
    pass


def check_shortcuts(T, keys):
    pair = shortcuts.conflicts(keys)
    if pair:
        raise Conflict(T('These shortcuts use the same key:') + ' ' + ' / '.join(map(T, pair)))


def save_settings(window, draft):
    """Validate, write and hand the new settings to the window."""
    check_shortcuts(window.T, draft['ui']['shortcuts'])
    cfg = config.validate(draft)
    config.save(cfg)
    # "Reset all" and "Import" replace the file; keep merging afterwards.
    window.cfg = cfg if isinstance(cfg, config.Settings) else config.tracked(cfg)


def save_profile(window, game, profile, memo):
    cfg = copy.deepcopy(window.cfg)
    cfg['profiles'][game.gid] = profile
    cfg = config.validate(cfg)
    config.save(cfg)
    window.cfg = cfg
    game.memo = memo
    window.persist()


class Form:
    """What both screens share: rows, edits and the meaning of Automatic."""

    def __init__(self, window):
        self.w = window
        self.T = window.T
        self.pt = window.cfg['ui']['language'] == 'pt-BR'
        self.errors = {}             # input that would be lost; blocks saving
        self.notes = {}              # messages that do not
        self._seen = {}
        self._report = None
        self.custom = set()          # lists switched to a typed value
        self._available = None

    def say(self, en, pt):
        return pt if self.pt else en

    def cached(self, key, compute):
        if key not in self._seen:
            self._seen[key] = compute()
        return self._seen[key]

    def found(self, key):
        """What automatic discovery finds for a program. Looked up once."""
        if self._report is None:
            from .. import provision
            cfg = self.config()
            try:
                self._report = provision.report({**cfg, 'runner_paths': dict.fromkeys(cfg['runner_paths'], '')})
            except (OSError, ValueError, RuntimeError):
                self._report = {}
        return self._report.get(key)

    def automatic(self, text=''):
        word = self.T('Automatic')
        return word + ' · ' + text if text else word

    def available(self):
        """Installed runners. Looked up once: it runs external programs."""
        if self._available is None:
            try:
                self._available = launcher.available_runners(self.config())
            except (OSError, ValueError, RuntimeError):
                self._available = {}
        return self._available

    def kind(self, option):
        return options.OPTIONS[option][0]

    def label(self, option):
        return options.OPTIONS[option][2 if self.pt else 1]

    def help(self, option):
        return options.OPTIONS[option][4 if self.pt else 3]

    def choice_label(self, option, value):
        for candidate, en, pt in self.choices(option):
            if candidate == value and type(candidate) is type(value):
                return self.say(en, pt)
        return clean(value) if value != '' else self.T('none')

    def choices(self, option):
        return options.choices(option)

    def effective(self, option, value):
        """What an automatic `value` currently turns into, in words."""
        key = option.partition('.')[2]
        cfg = self.config()
        if option == '.soundfont':
            if value == '':
                def look():
                    try:
                        return runners.soundfont({**cfg, 'soundfont': ''})
                    except (OSError, ValueError, RuntimeError):
                        return ''
                found = self.cached(('sf2', cfg['audio']['auto_soundfont']), look)
                return tidy(found) if found else self.T('none found')
            return tidy(value)
        if option.startswith('runner_paths.'):
            if value:
                return tidy(value)
            found = self.found(key)
            if not found:
                return self.T('not found')
            return tidy(found) if isinstance(found, (str, Path)) else 'Flatpak'
        if option.startswith('preferred.') and value == '':
            runner = runners.choose(key, False, '', self.available())[0]
            return runners.RUNNER_LABEL.get(runner) or self.T('nothing installed')
        if option == 'cheats.menu_key' and value == 'auto':
            try:
                return cheats.validate(cfg['cheats'])['menu_key']
            except ValueError:
                return self.T('a free key')
        if self.choices(option):
            return self.choice_label(option, value)
        if option == 'wine.prefix':
            return tidy(value or config.WINEPREFIX)
        if isinstance(value, list):
            return '; '.join(map(tidy, value)) if value else self.T('none')
        if isinstance(value, dict):
            return ', '.join(f'{k}={v}' for k, v in value.items()) if value else self.T('none')
        return clean(value) if value != '' else self.T('none')

    # -- rows -----------------------------------------------------------------
    def row(self, option):
        kind = self.kind(option)
        value = self.get(option)
        chosen = self.chosen(option)
        row = dict(kind=kind, label=self.label(option), help=self.help(option), auto=not chosen,
                   error=self.errors.get(option) or self.notes.get(option, ''), value='', text='', placeholder='',
                   options=[], index=0, items=[], buttons=[])
        if chosen:
            row['buttons'].append(dict(id='reset', label=self.T('Use automatic')))
        if kind == 'choice':
            values, row['options'] = self.menu(option)
            current = self.custom_value(option, value)
            row['value'] = (self.automatic(self.effective(option, self.default(option))) if not chosen
                            else self.effective(option, value))
            row['index'] = next((i for i, v in enumerate(values) if self.matches(v, value, chosen)), 0)
            if option in self.custom or current:
                row.update(kind='custom', text=clean(value) if chosen else '',
                           placeholder=self.T('Type a value'))
                if not chosen:
                    row['buttons'].append(dict(id='list', label=self.T('Show list')))
        elif kind == 'number':
            row['text'] = str(value)
            row['value'] = self.automatic(str(value)) if not chosen else str(value)
        elif kind == 'key':
            shown = value or self.T('none')
            row['value'] = self.automatic(shown) if not chosen else shown
        elif kind in ('text', 'file', 'folder', 'program'):
            row['text'] = clean(value) if chosen else ''
            row['placeholder'] = self.automatic(self.effective(option, self.default(option))) \
                if not chosen else self.T('empty')
            if kind != 'text':
                row['buttons'].insert(0, dict(id='browse', label=self.T('Browse…')))
            if kind == 'program':
                row['buttons'].insert(1, dict(id='detect', label=self.T('Detect')))
        else:                                              # folders, list, env
            if kind == 'env':
                row['items'] = [clean(f'{k} = {v}') for k, v in value.items()]
            else:
                row['items'] = [tidy(v) for v in value]
            if not chosen:
                row['value'] = self.automatic('' if value else self.T('none'))
        return row

    def custom_value(self, option, value):
        """True when a list option holds something that is not in its list."""
        return (option in options.OPEN_CHOICES and value not in [c[0] for c in self.choices(option)])

    def matches(self, candidate, value, chosen):
        if candidate is AUTO:
            return not chosen
        return chosen and type(candidate) is type(value) and candidate == value

    # -- edits ----------------------------------------------------------------
    def pick(self, option, index):
        values, _ = self.menu(option)
        if not 0 <= index < len(values):
            return
        value = values[index]
        self.errors.pop(option, None)
        self.custom.discard(option)
        if value is AUTO:
            self.reset(option)
        elif value is OTHER:
            self.custom.add(option)
        else:
            self.set(option, value)

    def step(self, option, delta):
        key = option.partition('.')[2]
        low, high = config.LIMITS[key]
        size = {'cover_w': 10, 'cover_h': 10, 'scroll_delay': 5, 'min_bytes': 1024}.get(key, 1)
        self.write(option, str(max(low, min(high, self.get(option) + delta * size))))

    def write(self, option, text):
        """Store what was typed. Emptying a text field returns it to Automatic."""
        self.errors.pop(option, None)
        key = option.partition('.')[2]
        if self.kind(option) == 'number':
            if not text.strip():
                self.reset(option)
                return
            if not re.fullmatch(r'\s*\d{1,12}\s*', text):
                self.errors[option] = self.T('Type a whole number.')
                return
            low, high = config.LIMITS[key]
            number = int(text)
            if not low <= number <= high:
                self.errors[option] = self.T('Allowed range:') + f' {low} – {high}'
            self.set(option, max(low, min(high, number)))
        elif text == '':
            self.reset(option)
        else:
            self.set(option, text)

    def add(self, option, text):
        text = text.strip()
        self.errors.pop(option, None)
        if not text:
            return False
        if self.kind(option) == 'env':
            name, sep, value = text.partition('=')
            name = name.strip()
            if not sep or not ENV_NAME.fullmatch(name):
                self.errors[option] = self.T('Use a name with letters, digits or _ and a value.')
                return False
            self.set(option, {**self.get(option), name: value.strip()})
            return True
        if option == 'mkxp.font_sub' and not re.fullmatch(r'[^>]+>[^>]+', text):
            self.errors[option] = self.T('Write it as Old font>New font.')
            return False
        if option == '.library_paths':
            text = str(Path(text).expanduser())
        current = self.get(option)
        self.set(option, list(dict.fromkeys([*current, text])))
        return True

    def remove(self, option, index):
        value = self.get(option)
        self.errors.pop(option, None)
        if not 0 <= index < len(value):
            return
        if self.kind(option) == 'env':
            drop = list(value)[index]
            self.set(option, {k: v for k, v in value.items() if k != drop})
        else:
            self.set(option, [v for i, v in enumerate(value) if i != index])


AUTO, OTHER = object(), object()


class SettingsForm(Form):
    def __init__(self, window):
        super().__init__(window)
        self.draft = copy.deepcopy(window.cfg)
        self.original = copy.deepcopy(dict(self.draft))

    def config(self):
        return self.draft

    def pages(self):
        return [dict(id=page, level=level, title=self.say(en, pt), intro=self.say(intro, intro_pt), ids=ids)
                for page, level, en, pt, intro, intro_pt, ids in options.SETTINGS_PAGES]

    def where(self, option):
        group, _, key = option.partition('.')
        if group == 'shortcuts':
            return self.draft['ui']['shortcuts'], key
        return (self.draft[group] if group else self.draft), key

    def default(self, option):
        group, _, key = option.partition('.')
        if group == 'shortcuts':
            return shortcuts.DEFAULTS[key]
        return copy.deepcopy((config.DEFAULTS[group] if group else config.DEFAULTS)[key])

    def get(self, option):
        store, key = self.where(option)
        return store[key]

    def set(self, option, value):
        store, key = self.where(option)
        store[key] = value

    def chosen(self, option):
        return self.get(option) != self.default(option)

    def reset(self, option):
        self.errors.pop(option, None)
        self.custom.discard(option)
        self.set(option, self.default(option))

    def kind(self, option):
        return 'action' if option.startswith('tool.') else super().kind(option)

    def menu(self, option):
        default = self.default(option)
        values = [AUTO]
        labels = [self.automatic(self.effective(option, default))]
        for value, en, pt in self.choices(option):
            # The default is the Automatic entry: listing it twice would make
            # one of the two impossible to select.
            if not (value == default and type(value) is type(default)):
                values.append(value)
                labels.append(self.say(en, pt))
        if option in options.OPEN_CHOICES:
            values.append(OTHER)
            labels.append(self.T('Other…'))
        return values, labels

    def row(self, option):
        if option.startswith('tool.'):
            en, pt, help_en, help_pt, button, button_pt = options.TOOLS[option]
            return dict(kind='action', label=self.say(en, pt), help=self.say(help_en, help_pt), auto=True,
                        error=self.notes.get(option, ''), value=self.say(button, button_pt), text='',
                        placeholder='', options=[], index=0, items=[], buttons=[])
        return super().row(option)

    def conflict(self, option, sequence):
        """The other shortcut already using `sequence`, or None."""
        keys = self.draft['ui']['shortcuts']
        name = option.partition('.')[2]
        return next((n for n in keys if n != name and sequence and keys[n] == sequence), None)

    def swap(self, option, other, sequence):
        keys = self.draft['ui']['shortcuts']
        name = option.partition('.')[2]
        keys[other], keys[name] = keys[name], sequence

    def reset_page(self, page):
        for entry in options.SETTINGS_PAGES:
            if entry[0] == page:
                for option in entry[6]:
                    if not option.startswith('tool.'):
                        self.reset(option)

    def reset_all(self):
        self.draft = copy.deepcopy(config.DEFAULTS)
        self.errors.clear()
        self.custom.clear()

    def load(self, path):
        self.draft = config.validate(json.loads(Path(path).read_text(
            encoding='utf-8-sig', errors='surrogateescape')))
        self.errors.clear()
        self.custom.clear()

    def export(self, path):
        if any(Path(path).resolve().is_relative_to(Path(g.path).resolve()) for g in self.w.games):
            raise ValueError(self.T('Choose a place outside your game folders.'))
        config.atomic(Path(path), json.dumps(self.draft, indent=2).encode())

    def dirty(self):
        return dict(self.draft) != self.original

    def save(self):
        save_settings(self.w, self.draft)


class ProfileForm(Form):
    """Per-game choices. A key that is absent means Automatic (inherited)."""

    def __init__(self, window, game):
        super().__init__(window)
        self.g = game
        self.profile = copy.deepcopy(window.cfg['profiles'].get(game.gid, {}))
        self.memo = game.memo
        self.original = self.pruned()

    def config(self):
        return self.w.cfg

    def store(self, option, create=False):
        group, _, key = option.partition('.')
        if group not in ('cheats', 'easyrpg'):
            return self.profile, key
        if create:
            return self.profile.setdefault(group, {}), key
        return self.profile.get(group, {}), key

    def default(self, option):
        """The value in effect when this game chooses nothing."""
        group, _, key = option.partition('.')
        cfg = self.w.cfg
        if option == 'profile.runner':
            return self.g.runner_override or cfg['preferred'].get(self.g.engine, '')
        if option == 'profile.args':
            return ''
        if option == 'profile.env':
            return {}
        if option == '.soundfont':
            return cfg['soundfont']
        return copy.deepcopy(cfg[group][key])

    def get(self, option):
        store, key = self.store(option)
        return store[key] if key in store else self.default(option)

    def chosen(self, option):
        store, key = self.store(option)
        return key in store

    def set(self, option, value):
        store, key = self.store(option, True)
        store[key] = value

    def reset(self, option):
        self.errors.pop(option, None)
        self.custom.discard(option)
        store, key = self.store(option)
        store.pop(key, None)

    def label(self, option):
        if option.startswith('cheats.') and option.endswith('test_play'):
            return self.say('Test mode', 'Modo de teste')
        return super().label(option)

    def choices(self, option):
        if option == 'profile.runner':
            names = options.compatible_runners(self.g.engine)
            stored = self.profile.get('runner')
            if stored and stored not in names:
                names = [*names, stored]
            return [(n, runners.RUNNER_LABEL.get(n, n), runners.RUNNER_LABEL.get(n, n)) for n in names]
        return super().choices(option)

    def effective(self, option, value):
        if option == 'profile.runner':
            runner = runners.choose(self.g.engine, self.g.has_movies, value, self.available())[0]
            return runners.RUNNER_LABEL.get(runner) or self.T('nothing installed')
        if option == 'cheats.menu_key' and value == 'auto':
            try:
                merged = {**self.w.cfg['cheats'], **self.profile.get('cheats', {})}
                return cheats.validate(merged)['menu_key']
            except ValueError:
                return self.T('a free key')
        return super().effective(option, value)

    def menu(self, option):
        default = self.default(option)
        values = [AUTO]
        labels = [self.automatic(self.effective(option, default))]
        for value, en, pt in self.choices(option):
            # "Detect" is what Automatic already does when nothing general is set.
            if (option in options.OPEN_CHOICES and value == '' and default == ''
                    and self.profile.get('easyrpg', {}).get('encoding') != ''):
                continue
            values.append(value)
            labels.append(self.say(en, pt))
        if option == 'profile.runner':
            # A stored empty runner means "ignore the general preference".
            if default or self.profile.get('runner') == '':
                values.append('')
                labels.append(self.T('Best available (ignore preference)'))
        if option in options.OPEN_CHOICES:
            values.append(OTHER)
            labels.append(self.T('Other…'))
        return values, labels

    def choice_label(self, option, value):
        if option == 'profile.runner' and value == '':
            return self.T('Best available (ignore preference)')
        return super().choice_label(option, value)

    def blank(self, option):
        self.errors.pop(option, None)
        self.set(option, '')

    def engine_pages(self):
        g = self.g
        lcf = g.engine in detect.LCF_ENGINES
        overridden = lambda option: self.chosen(option)
        playing = ['profile.runner']
        if g.engine not in detect.NWJS_ENGINES or overridden('.soundfont'):
            playing.append('.soundfont')
        tools = ['cheats.enable_cheats', 'cheats.backup_saves']
        if lcf:
            tools.append('cheats.test_play')
        else:
            tools += ['cheats.turbo_factor', 'cheats.speed_hud', 'cheats.speed_indicator']
        compat = [o for o in ('easyrpg.encoding', 'easyrpg.fix_asset_names') if lcf or overridden(o)]
        compat += ['profile.args', 'profile.env']
        ingame = [] if lcf else ['cheats.' + k for k in (
            'cycle_speed', 'hold_turbo', 'toolbar_key', 'menu_key', 'toolbar_visible', 'floating_menu',
            'toast_seconds', 'auto_scroll', 'scroll_delay', 'keep_menu', 'integer_scaling')
            if k != 'integer_scaling' or g.engine in detect.RGSS_ENGINES or overridden('cheats.' + k)]
        return playing, tools, compat, ingame

    def capability(self):
        if selected(self.w.cfg, self.g) == runners.WINE:
            return self.T('Cheats do not work with Wine.')
        engine = self.g.engine
        return self.T('EasyRPG: F / G • F9 in TestPlay' if engine in detect.LCF_ENGINES else
                      'mkxp-z: toolbar, speed and RGSS menu' if engine in detect.RGSS_ENGINES else
                      'NW.js: toolbar, speed and menu • standard projects' if engine in detect.NWJS_ENGINES else
                      'Cheats do not work with this game.')

    def guide(self):
        """True when the EasyRPG key guide applies to this game."""
        return self.g.engine in detect.LCF_ENGINES and selected(self.w.cfg, self.g) != runners.WINE

    def pages(self):
        playing, tools, compat, ingame = self.engine_pages()
        pages = [
            dict(id='details', level='basic', title=self.T('Details'),
                 intro=self.T('About this game.'), ids=['info.engine', 'info.path', 'info.played', 'info.memo']),
            dict(id='playing', level='basic', title=self.T('Playing'),
                 intro=self.T('Automatic follows your general Settings.'), ids=playing),
            dict(id='cheats', level='basic', title=self.T('Cheats & speed'),
                 intro=self.capability().rstrip('.') + '. ' + self.T('Experimental. Back up your saves first.'),
                 ids=tools + (['info.guide'] if self.guide() else [])),
            dict(id='compat', level='advanced', title=self.T('Compatibility'),
                 intro=self.T('Change these only to fix a game that misbehaves.'), ids=compat),
        ]
        if ingame:
            pages.append(dict(id='ingame', level='advanced', title=self.T('In-game tools'),
                              intro=self.T('Keys and behaviour of the cheat toolbar.'), ids=ingame))
        return pages

    def info(self, option):
        """Read-only facts, the notes field and two buttons."""
        from . import lumen_art
        g = self.g
        base = dict(kind='info', help='', auto=True, error='', value='', text='', placeholder='',
                    options=[], index=0, items=[], buttons=[])
        key = option.partition('.')[2]
        if key == 'engine':
            base.update(label=self.T('Engine'), value=clean(g.label))
        elif key == 'path':
            base.update(label=self.T('Folder'), value=tidy(g.path),
                        buttons=[dict(id='open', label=self.T('Open folder'))])
        elif key == 'played':
            last = (time.strftime('%Y-%m-%d %H:%M', time.localtime(g.last_played))
                    if g.last_played else self.T('Never'))
            cover = lumen_art.probe(g.cover, Path(g.path).name)
            text = (f"{g.play_count} {self.T('play' if g.play_count == 1 else 'plays')}"
                    f"  ·  {self.T('Last played')}: {last}")
            if cover:
                text += f"  ·  {self.T('Cover')}: {cover[0]}×{cover[1]}"
            base.update(label=self.T('History'), value=text)
        elif key == 'memo':
            base.update(kind='text', label=self.T('Notes'), help=self.T('Anything you want to remember.'),
                        text=clean(self.memo), placeholder=self.T('No notes yet'))
        else:
            base.update(kind='action', label=self.T('EasyRPG controls'),
                        help=self.T('Keys the Player already has.'), value=self.T('Show'))
        return base

    def row(self, option):
        if option.startswith('info.'):
            return self.info(option)
        row = super().row(option)
        if option == '.soundfont':
            # An explicit empty value searches automatically even though a
            # general file is set.
            if self.w.cfg['soundfont'] and self.profile.get('soundfont') != '':
                row['buttons'].append(dict(id='blank', label=self.T('Search for one')))
            if self.profile.get('soundfont') == '':
                row['placeholder'] = self.T('Search for one')
        return row

    def write(self, option, text):
        if option == 'info.memo':
            self.memo = text
            return
        if option == 'profile.args':
            self.errors.pop(option, None)
            if text == '':
                self.reset(option)
                return
            self.set(option, text)
            try:
                check_field('args', text)
            except ValueError as exc:
                self.errors[option] = friendly(self.T, exc)
            return
        super().write(option, text)

    def pruned(self):
        out = {k: v for k, v in self.profile.items() if not (k in ('cheats', 'easyrpg') and v == {})}
        return copy.deepcopy(out), self.memo

    def dirty(self):
        return self.pruned() != self.original

    def save(self):
        # A bad surrogate in an unchanged note must survive the round trip.
        memo = self.g.memo if self.memo == clean(self.g.memo) else self.memo
        save_profile(self.w, self.g, self.pruned()[0], memo)
