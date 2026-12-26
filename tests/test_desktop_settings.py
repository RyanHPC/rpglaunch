import tests  # noqa: F401  puts src/ on the path
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from rpgrimoire import config


class DesktopSettings(unittest.TestCase):
    def test_disk_hit(self):
        try:
            from rpgrimoire.ui import thumbs
        except ImportError:
            self.skipTest('no Qt')
        with tempfile.TemporaryDirectory() as tmp, patch.object(config,'CACHE_DIR',Path(tmp)):
            path = str(Path(tmp)/'source.png')
            img = thumbs.QImage(100,200,thumbs.QImage.Format_RGB32)
            img.fill(0xff8899aa)
            self.assertTrue(img.save(path))
            self.assertEqual(thumbs.decode(path,30,40).height(),40)
            with patch.object(thumbs,'QImageReader',side_effect=AssertionError):
                self.assertEqual(thumbs.decode(path,30,40).width(),30)

    def test_upgrade(self):
        old = {'ui':{'shortcuts':{'Play':42,'Favorite':'Ctrl+1'}},'extra':True}
        new = config.validate(old)
        keys = new['ui']['shortcuts']
        self.assertTrue(new['extra'])
        self.assertEqual(keys['Play'],'Return')
        self.assertEqual(keys['Grid'],'')
        self.assertEqual(old['ui']['shortcuts']['Play'],42)
        self.assertEqual(config.validate(new),new)

    def test_swap(self):
        from rpgrimoire import shortcuts
        keys=shortcuts.DEFAULTS.copy()
        shortcuts.swap(keys,'Search','Commands')
        self.assertEqual(keys['Search'],'Ctrl+K')
        self.assertFalse(shortcuts.conflicts(keys))
        keys.update(shortcuts.DEFAULTS)
        self.assertEqual(keys['Search'],'Ctrl+F')

    @unittest.skipUnless(__import__('os').getenv('QT_QPA_PLATFORM')=='offscreen','Qt only')
    def test_record(self):
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
        except ImportError:
            self.skipTest('no Qt')
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.settings import Settings, GROUPS
        app=QApplication.instance() or QApplication([])
        with patch('rpgrimoire.library.load_index',return_value=[]):
            w=Window(config.validate({}))
        s=Settings(w)
        s.nav.setCurrentRow(list(GROUPS).index('Shortcuts'))
        s.show()
        ed=s.editors['shortcuts','Search']
        ed.setFocus()
        app.processEvents()
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes) as confirm:
            QTest.keyClick(ed,Qt.Key_K,Qt.ControlModifier)
            confirm.assert_called_once()
        self.assertEqual(s.draft['ui']['shortcuts']['Commands'],'Ctrl+F')
        QTest.keyClick(ed,Qt.Key_Backspace)
        self.assertEqual(ed.keySequence().toString(),'')
        s.reset()
        self.assertEqual(ed.keySequence().toString(),'Ctrl+F')
        s.reject()
        w.close()

    def test_backup(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(config,'ensure_dirs'), patch.object(config,'CONFIG_FILE',Path(tmp)/'config.json'):
            config.CONFIG_FILE.write_text('{}')
            cfg=config.load()
            cfg['ui']['theme']='contrast'
            config.save(cfg)
            config.save(config.load())
            self.assertEqual(config.load()['ui']['theme'],'contrast')
            self.assertEqual((Path(tmp)/'config.pre-noctis.json').read_text(),'{}')
