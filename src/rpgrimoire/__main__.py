import sys

from . import config, migrate


def _show(kind, message):
    message = message.encode('utf-8', 'backslashreplace').decode('utf-8')
    print(f'rpgrimoire: {kind}{message}', file=sys.stderr)


# Before anything else is imported: some modules read the folders when loaded.
notes, warnings = migrate.run()
for note in notes:
    _show('', note)
for warning in warnings:
    config.PROBLEMS.append(warning)     # also shown by the window and by doctor
    _show('warning: ', warning)

from .cli import main  # noqa: E402

sys.exit(main())
