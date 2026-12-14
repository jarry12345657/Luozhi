"""Smoke the real QML components without reading a user's history or opening a mic."""

import os
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

from app import Config


class QtDesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"}):
            from qt_ui import QtStatus

            cfg = replace(Config.from_env(), input_device=None, save_audio=False, history_days=30)
            cls.dispatch = Mock()
            cls.ui = QtStatus(cfg, cls.dispatch, lambda **opts: replace(cfg, **opts),
                              lambda: [{"timestamp": "2026-01-01T10:15", "raw": "raw", "refined": "result"}],
                              lambda: "Git", Mock(), preview=True)
            cls.ui.panel.resize(908, 652)
            cls.ui.panel.show()

    @classmethod
    def tearDownClass(cls):
        cls.ui.panel.hide()
        cls.ui.bar.hide()
        cls.ui.timer.stop()

    def test_pages_render_without_qml_warnings(self):
        warnings = []
        self.ui.engine.warnings.connect(lambda errors: warnings.extend(msg.toString() for msg in errors))
        for i in (1, 2, 3, 4, 0):
            self.ui.panel.present(i, "example")
            self.ui.app.processEvents()
            self.assertEqual(self.ui.panel.property("page"), i)
            self.assertFalse(self.ui.panel.grabWindow().isNull())
        self.assertEqual(warnings, [])

    def test_history_and_retry_use_same_record(self):
        entry = self.ui.history()[0]
        self.assertEqual(entry["raw"], "raw")
        self.ui.retry(entry["id"])
        self.dispatch.assert_called_with("retry", self.ui.entries[0])

    def test_queue_displays_only_when_active(self):
        self.ui.set_state("recording", "正在听写")
        self.ui.set_level(0.06)
        self.ui.tick()
        self.ui.app.processEvents()
        self.assertTrue(self.ui.bar.isVisible())
        self.assertGreater(self.ui.levels[-1], 0)
        self.ui.set_state("ready")
        self.ui.tick()
        self.assertFalse(self.ui.bar.isVisible())

    def test_settings_keep_the_initial_retention(self):
        cfg = self.ui.config
        status = self.ui.save(0, self.ui.styleIndex, self.ui.languageIndex, self.ui.daysIndex,
                              cfg.save_history, cfg.save_audio, False)
        self.assertEqual(status, "已保存设置")
        self.assertEqual(self.ui.config.history_days, 30)
        self.assertFalse(self.ui.config.paste_after_refine)
