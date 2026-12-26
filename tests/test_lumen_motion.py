"""Scrolling and transitions of the Qt Quick library.

Wheel events are built the way Qt's Wayland platform sends them: two fingers
give Begin/Update/End, a wheel notch has no phase (and, from Qt 6.12, carries a
pixelDelta as well).
"""
import tests  # noqa: F401  puts src/ on the path
import os
import unittest

from rpgrimoire import library
from tests import test_lumen


@unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen only')
class MotionTests(unittest.TestCase):
    setUpClass = classmethod(test_lumen.QuickTests.__dict__['setUpClass'].__func__)

    def setUp(self):
        test_lumen.QuickTests.setUp(self)
        from PySide6.QtTest import QTest
        self.wait = QTest.qWait
        self.fill(60)

    def fill(self, count):
        self.w.resize(1366, 768)
        self.w.games = [library.Game('%02d' % i, '/missing', 'Game %02d' % i, 'rmxp')
                        for i in range(count)]
        self.w.refresh()
        self.wait(200)

    def item(self, name):
        from PySide6.QtQuick import QQuickItem
        return self.w.scene.findChild(QQuickItem, name)

    def y(self):
        return self.item('groveList').property('contentY')

    def wheel(self, pixel=0, angle=0, phase=None, wheel=False):
        from PySide6.QtCore import Qt, QPoint, QPointF
        from PySide6.QtGui import QWheelEvent
        view, grid = self.w.centralWidget(), self.item('groveList')
        at = grid.mapToScene(QPointF(grid.width() / 2, grid.height() / 2))
        event = QWheelEvent(
            at, view.mapToGlobal(at.toPoint()), QPoint(0, pixel), QPoint(0, angle),
            Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase if phase is None else phase, False,
            Qt.MouseEventNotSynthesized if wheel else Qt.MouseEventSynthesizedBySystem)
        self.app.sendEvent(view, event)

    def swipe(self, pixels, steps=6, rest=0):
        """Two fingers moving `pixels` in all (negative: further down the list)."""
        from PySide6.QtCore import Qt
        self.wheel(phase=Qt.ScrollBegin)
        for _ in range(steps):
            self.wheel(pixels // steps, -12 * pixels // steps, Qt.ScrollUpdate)
            self.wait(10)
        if rest:
            self.wait(rest)
        lifted = self.y()
        self.wheel(phase=Qt.ScrollEnd)
        return lifted

    def reduce_motion(self):
        self.w.cfg['ui']['reduce_motion'] = True
        self.w.refresh()
        self.wait(100)

    def test_fingers_rest_anywhere(self):
        for mode in ('Grid', 'List'):
            with self.subTest(mode):
                self.w.request(mode)
                self.w.pick(0)
                self.item('glide').setProperty('pixel', 1)
                self.item('groveList').setProperty('contentY', 0)
                self.wait(100)
                lifted = self.swipe(-102, rest=120)
                self.assertAlmostEqual(lifted, 102, delta=1)
                step = self.item('groveList').property('step')
                self.assertGreater(102 % step, 1)
                self.wait(600)
                self.assertAlmostEqual(self.y(), 102, delta=1)
                self.assertFalse(self.item('glide').property('busy'))

    def test_inertia(self):
        lifted = self.swipe(-120)
        self.wait(100)
        early = self.y()
        self.assertGreater(early, lifted + 30)
        self.wait(2500)
        final = self.y()
        self.assertGreater(final, early)
        # It comes to rest and nothing keeps running or pulls it back.
        self.assertFalse(self.item('glide').property('busy'))
        self.wait(300)
        self.assertEqual(self.y(), final)

    def test_new_touch_stops_the_glide(self):
        from PySide6.QtCore import Qt
        self.swipe(-240)
        self.wait(60)
        self.wheel(phase=Qt.ScrollBegin)
        held = self.y()
        self.wait(200)
        self.assertEqual(self.y(), held)
        self.wheel(phase=Qt.ScrollEnd)

    def test_bounds(self):
        self.swipe(300)
        self.wait(200)
        self.assertEqual(self.y(), 0)
        grid = self.item('groveList')
        end = grid.property('contentHeight') - grid.height()
        self.swipe(-60000, steps=2)
        self.wait(200)
        self.assertAlmostEqual(self.y(), end, delta=1)

    def test_wheel_is_smooth(self):
        notch = self.item('glide').property('notch')
        self.wheel(-15, -120, wheel=True)
        self.wait(30)
        self.assertTrue(0 < self.y() < notch)
        self.wheel(-15, -120, wheel=True)
        self.wait(700)
        self.assertAlmostEqual(self.y(), 2 * notch, delta=1)

    def test_reduced_motion(self):
        self.reduce_motion()
        notch = self.item('glide').property('notch')
        self.wheel(-15, -120, wheel=True)
        self.assertAlmostEqual(self.y(), notch, delta=1)
        lifted = self.swipe(-120)
        self.wait(300)
        self.assertEqual(self.y(), lifted)
        self.w.pick(20)
        self.wait(50)
        self.assertFalse(self.item('cover').property('tuning'))

    def test_pointer_over_covers_while_scrolling(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtTest import QTest
        for mode in ('Grid', 'List'):
            with self.subTest(mode):
                self.w.request(mode)
                self.w.pick(0)
                self.wait(100)
                grid = self.item('groveList')
                grid.setProperty('contentY', 0)
                at = grid.mapToScene(QPointF(grid.width() * .3, grid.height() * .4)).toPoint()
                QTest.mouseMove(self.w.windowHandle(), at)
                self.wait(300)
                chosen = self.w.grid.currentRow()
                self.swipe(-600)
                self.wait(2500)
                self.assertGreater(self.y(), 500)
                self.assertEqual(self.w.grid.currentRow(), chosen)
                # A real movement afterwards picks what is under the pointer.
                QTest.mouseMove(self.w.windowHandle(), at + type(at)(12, 9))
                self.wait(300)
                self.assertNotEqual(self.w.grid.currentRow(), chosen)

    def test_does_not_jump_back(self):
        self.swipe(-900, rest=120)
        place = self.y()
        # A geometry change and a refresh of the same games keep the place.
        self.w.resize(1366, 760)
        self.wait(200)
        self.assertAlmostEqual(self.y(), place, delta=1)
        self.w.games[30].favorite = True
        self.w.refresh()
        self.wait(200)
        self.assertAlmostEqual(self.y(), place, delta=1)
        # Another list starts at its selection again.
        self.w.games = self.w.games[:40]
        self.w.refresh()
        self.wait(200)
        self.assertEqual(self.y(), 0)

    def test_keyboard_shows_the_whole_game(self):
        for mode in ('Grid', 'List'):
            with self.subTest(mode):
                self.w.request(mode)
                self.w.pick(0)
                self.wait(100)
                grid = self.item('groveList')
                for row in (17, 16, 41, 3, 59, 0):
                    self.swipe(-70, rest=120)
                    self.w.scene.moveTo(row)
                    self.wait(900)
                    step = grid.property('step')
                    top = row // grid.property('columns') * step
                    self.assertGreaterEqual(top, self.y() - 1)
                    self.assertLessEqual(top + step, self.y() + grid.height() + 1)

    def test_scroll_bar_drags(self):
        from PySide6.QtCore import Qt, QPoint, QPointF
        from PySide6.QtTest import QTest
        bar = self.item('libraryBar')
        start = bar.mapToScene(QPointF(8, 20)).toPoint()
        window = self.w.windowHandle()
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start)
        for step in range(1, 9):
            QTest.mouseMove(window, start + QPoint(0, step * 13))
            self.wait(15)
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, start + QPoint(0, 104))
        place = self.y()
        self.assertGreater(place, 300)
        self.wait(300)
        self.assertEqual(self.y(), place)

    def test_edges_fade_only_where_cut(self):
        top, bottom = self.item('fadeTop'), self.item('fadeBottom')
        self.assertFalse(top.isVisible())
        self.assertFalse(bottom.isVisible())
        self.swipe(-102, rest=120)
        self.assertTrue(top.isVisible())
        self.assertTrue(bottom.isVisible())

    def test_quick_changes_do_not_pile_up(self):
        cover, frame = self.item('cover'), self.item('heroFrame')
        front, old = self.item('coverFront'), self.item('coverOld')
        for row in range(1, 16):
            self.w.pick(row)
            self.wait(25)
            # The newest picture is never faint while games go by.
            if row > 1:
                self.assertGreaterEqual(front.property('opacity'), .6)
        self.assertTrue(cover.property('tuning'))
        self.wait(700)
        self.assertFalse(cover.property('tuning'))
        self.assertEqual(front.property('opacity'), 1)
        self.assertEqual(old.property('opacity'), 0)
        self.assertEqual(frame.width(), front.width())
        self.assertEqual(frame.height(), front.height())
        self.assertEqual(self.item('heroTitle').property('text'), 'Game 15')
        self.assertEqual(self.item('heroTitle').property('opacity'), 1)

    def test_clicks_reach_the_covers(self):
        from unittest.mock import patch
        from PySide6.QtCore import Qt, QPointF
        from PySide6.QtTest import QTest
        grid, window = self.item('groveList'), self.w.windowHandle()
        at = grid.mapToScene(QPointF(grid.property('cellWidth') * 1.5,
                                     grid.property('step') * .5)).toPoint()
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, at)
        self.assertEqual(self.w.grid.currentRow(), 1)
        self.wait(600)
        QTest.mouseClick(window, Qt.RightButton, Qt.NoModifier, at)
        self.assertTrue(self.w.channelsOpen())
        self.w.request('back')
        self.wait(600)
        with patch.object(type(self.w), 'play') as play:
            QTest.mouseDClick(window, Qt.LeftButton, Qt.NoModifier, at)
            self.wait(50)
        play.assert_called()

    def test_press_stops_a_fast_glide_without_picking(self):
        from PySide6.QtCore import Qt, QPointF
        from PySide6.QtTest import QTest
        grid = self.item('groveList')
        at = grid.mapToScene(QPointF(grid.width() * .7, grid.height() * .5)).toPoint()
        self.swipe(-600)
        self.wait(40)
        QTest.mouseClick(self.w.windowHandle(), Qt.LeftButton, Qt.NoModifier, at)
        held = self.y()
        self.wait(250)
        self.assertEqual(self.y(), held)
        self.assertEqual(self.w.grid.currentRow(), 0)

    def test_one_picture_per_change(self):
        front = self.item('coverFront')
        changes = []
        front.sourceChanged.connect(lambda *_: changes.append(1))
        self.w.games[3].alias = 'A long title that wraps ' * 4
        self.w.refresh()
        self.wait(200)
        for row in (3, 1):          # to a title of several lines, and back
            del changes[:]
            self.w.pick(row)
            self.wait(500)
            self.assertEqual(len(changes), 1)

    def test_nothing_redraws_at_rest(self):
        self.w.scene.setProperty('focused', False)     # the glitch is not under test
        self.swipe(-200)
        self.w.pick(5)
        self.wait(2800)
        frames = []
        self.w.centralWidget().quickWindow().afterRendering.connect(lambda: frames.append(1))
        self.wait(500)
        self.assertLessEqual(len(frames), 1)

    def test_glide_follows_the_fingers_clock(self):
        # Events may be handled late and all at once: the speed comes from
        # their own timestamps. Wayland also delivers Begin and End twice.
        from PySide6.QtCore import Qt, QPoint, QPointF
        from PySide6.QtGui import QWheelEvent
        view, grid = self.w.centralWidget(), self.item('groveList')
        at = grid.mapToScene(QPointF(grid.width() / 2, grid.height() / 2))

        def send(pixel, phase, stamp):
            event = QWheelEvent(at, view.mapToGlobal(at.toPoint()), QPoint(0, pixel),
                                QPoint(0, -12 * pixel), Qt.NoButton, Qt.NoModifier, phase,
                                False, Qt.MouseEventSynthesizedBySystem)
            event.setTimestamp(stamp)
            self.app.sendEvent(view, event)

        travel = []
        for speed_gap in (8, 40):       # the same distance, fast and slow
            grid.setProperty('contentY', 0)
            send(0, Qt.ScrollBegin, 5000)
            send(0, Qt.ScrollBegin, 5000)
            for i in range(1, 9):
                send(-20, Qt.ScrollUpdate, 5000 + i * speed_gap)
            send(0, Qt.ScrollEnd, 5000 + 9 * speed_gap)
            send(0, Qt.ScrollEnd, 5000 + 9 * speed_gap)
            self.wait(2600)
            travel.append(self.y() - 160)
        # v * 0.325 s, with v = 20 units per 8 ms.
        self.assertAlmostEqual(travel[0], 812, delta=40)
        self.assertLess(travel[1], travel[0] / 3)
