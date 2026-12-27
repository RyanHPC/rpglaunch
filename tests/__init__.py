"""Shared test setup; every test module imports this first.

Puts src/ on the import path, gives the run a throwaway HOME so that no test can
reach the user's library, settings, log, cache or Wine prefix, and selects Qt's
offscreen platform when there is no display (SSH, CI)."""
import atexit
import os
import shutil
import site
import sys
import tempfile

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
if SRC not in sys.path:
    sys.path.insert(0, SRC)

SANDBOX = tempfile.mkdtemp(prefix='rpgrimoire-tests-')
atexit.register(shutil.rmtree, SANDBOX, ignore_errors=True)
# Child processes must still find packages installed with `pip install --user`,
# and an X11 session must still find its cookie.
os.environ.setdefault('PYTHONUSERBASE', site.getuserbase())
os.environ.setdefault('XAUTHORITY', os.path.expanduser('~/.Xauthority'))
os.environ['HOME'] = SANDBOX
# Unset, the XDG folders follow HOME.
for _name in ('XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_STATE_HOME', 'XDG_CACHE_HOME'):
    os.environ.pop(_name, None)

# Without a display Qt aborts the whole process instead of raising.
if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    os.environ.setdefault('QT_QUICK_BACKEND', 'software')
