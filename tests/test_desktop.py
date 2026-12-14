import os
import threading
import time
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import app
import shortcuts
from desktop_ui import VoiceMeter, tray_icon


class Shortcuts(unittest.TestCase):
    def setUp(self):
        self.actions = []
        self.recording = False
        with patch.dict(os.environ, {}, clear=True):
            cfg = app.Config.from_env()
        combos = {frozenset(keys.split("+")): action for action, keys in shortcuts.bindings(cfg).items()
                  if "right alt" in keys}
        self.hook = shortcuts.AltGestures(combos, self.actions.append, lambda: self.recording)

    def key(self, name, down=True):
        sc = {"right alt": 56, "alt": 56, "right shift": 54, "space": 57, "esc": 1}.get(name, 0)
        return self.hook(SimpleNamespace(scan_code=sc, name=name, event_type="down" if down else "up"))

    def test_only_right_alt_and_no_repeat(self):
        self.assertTrue(self.key("alt"))
        self.assertTrue(self.key("alt", False))
        self.assertFalse(self.key("right alt"))
        self.assertFalse(self.key("right alt"))
        self.assertEqual(self.actions, [])
        self.assertFalse(self.key("right alt", False))
        self.assertEqual(self.actions, ["toggle"])

    def test_chords_release_either_way(self):
        for second in ("space", "right shift"):
            for first_up in ("right alt", second):
                self.key("right alt")
                self.assertFalse(self.key(second))
                n = len(self.actions)
                self.key(first_up, False)
                self.assertEqual(len(self.actions), n)
                self.key(second if first_up == "right alt" else "right alt", False)
        self.assertEqual(self.actions, ["edit", "edit", "translate", "translate"])

    def test_other_combinations_do_not_record(self):
        for k in ("left shift", "tab", "a"):
            self.key("right alt")
            self.key(k)
            self.key(k, False)
            self.key("right alt", False)
        self.assertEqual(self.actions, [])

    def test_cancel_only_when_recording(self):
        self.assertTrue(self.key("esc"))
        self.key("esc", False)
        self.recording = True
        self.assertFalse(self.key("esc"))
        self.assertFalse(self.key("esc", False))
        self.assertEqual(self.actions, ["cancel"])


class Pipeline(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stdout(StringIO()))
        stack.enter_context(patch.dict(os.environ, {}, clear=True))
        self.folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch("app.app_base_dir", return_value=self.folder))
        self.cfg = replace(app.Config.from_env(), asr_provider="mimo", llm_api_key="dummy")
        self.path = self.folder / "sample.wav"
        self.path.write_bytes(b"sample")
        self.status = Mock()
        self.emit = stack.enter_context(patch("app.emit_text", return_value="Paste sent to original window"))
        self.asr = stack.enter_context(patch("app.transcribe", return_value="口述"))
        self.rms = stack.enter_context(patch("app.wav_rms", return_value=0.05))
        stack.enter_context(patch("app.get_active_window", return_value=SimpleNamespace(title="same")))

    def test_online_self_test_calls_asr_and_not_whisper(self):
        with patch("app.get_local_whisper_model") as local:
            app.self_test_asr(self.cfg, str(self.path))
            self.asr.assert_called_once_with(self.path, self.cfg)
            local.assert_not_called()
            with self.assertRaises(ValueError):
                app.self_test_asr(self.cfg, "")

    def test_failed_asr_preserves_diagnostics_only_when_enabled(self):
        self.asr.side_effect = TimeoutError()
        app.process_audio(self.path, replace(self.cfg, save_audio=True), self.status)
        self.assertFalse(self.path.exists())
        folder = self.folder / "recordings"
        self.assertEqual(next(folder.glob("*.wav")).read_bytes(), b"sample")
        self.assertIn("error=TimeoutError", next(folder.glob("*.txt")).read_text(encoding="utf-8"))
        self.emit.assert_not_called()

    def test_bad_wav_does_not_break_worker(self):
        self.rms.side_effect = ValueError()
        app.process_audio(self.path, self.cfg, self.status)
        self.assertFalse(self.path.exists())
        self.assertFalse((self.folder / "recordings").exists())
        self.emit.assert_not_called()

    def test_timeout_protects_special_modes(self):
        with patch("app.refine_text", side_effect=TimeoutError()):
            for mode in ("edit", "ask", "translate", "translate_en"):
                app.process_audio(self.path, self.cfg, self.status, "original" if mode == "edit" else "", mode)
            self.emit.assert_not_called()

    def test_dictation_can_fall_back(self):
        with patch("app.refine_text", side_effect=TimeoutError()):
            app.process_audio(self.path, self.cfg, self.status)
        self.emit.assert_called_once_with("口述", self.cfg, None)
        self.assertEqual(app.read_history_entries(self.cfg)[0]["error"], "TimeoutError")

    def test_answer_or_untagged_response_never_replaces_selection(self):
        for answer in ("ANSWER: 解释", "回覆"):
            with patch("app.refine_text", return_value=answer):
                app.process_audio(self.path, self.cfg, self.status, "original", "edit")
        self.emit.assert_not_called()
        self.assertEqual(self.status.show_result.call_count, 2)

    def test_changed_selection_previews_but_does_not_paste(self):
        with patch("app.refine_text", return_value="EDIT: 新版"), patch("app.capture_selected_text", return_value="other"):
            app.process_audio(self.path, self.cfg, self.status, "original", "edit", target_window=app.get_active_window())
        self.emit.assert_not_called()
        self.status.show_result.assert_called_once_with("新版")

    def test_same_selection_can_be_replaced(self):
        target = app.get_active_window()
        with patch("app.refine_text", return_value="\nEDIT: 新版"), patch("app.capture_selected_text", return_value="old"):
            app.process_audio(self.path, self.cfg, self.status, "old", "edit", target_window=target)
        self.emit.assert_called_once_with("新版", self.cfg, target)

    def test_stale_clipboard_is_never_selected(self):
        with patch("app.pyautogui.hotkey"), patch("app.time.sleep"), patch("app.clipboard_version", return_value=4), \
                patch("app.pyperclip.paste", return_value="secret"), patch("app.pyperclip.copy") as copy:
            self.assertEqual(app.capture_selected_text(), "")
            copy.assert_not_called()

    def test_no_special_mode_without_key(self):
        with self.assertRaises(RuntimeError):
            app.refine_text("command", replace(self.cfg, llm_api_key=""), mode_override="ask")

    def test_shortcuts_do_not_erase_longer_sentences_or_translate_templates(self):
        cfg = replace(self.cfg, snippets="插入日报=模板")
        self.assertIsNone(app.find_snippet("我不想插入日报模板。", cfg))
        self.assertEqual(app.find_snippet("请帮我插入日报。", cfg), "模板")
        with self.assertRaises(RuntimeError):
            app.refine_text("插入日报", replace(cfg, llm_api_key=""), mode_override="translate")

    def test_english_spacing(self):
        self.assertEqual(app.clean_funasr_text("使 用 git status"), "使用 git status")

    def test_recorder_releases_stream_on_failure_and_cancel(self):
        rec = app.Recorder()
        with patch("app.sd.InputStream") as stream:
            stream.return_value.start.side_effect = RuntimeError()
            with self.assertRaises(RuntimeError):
                rec.start(3)
            stream.return_value.close.assert_called_once()
            self.assertFalse(rec.is_recording)
            stream.return_value.start.side_effect = None
            rec.start(3)
            self.assertTrue(rec.is_recording)
            rec.cancel()
            self.assertIsNone(rec.stop())

    def test_history_pruning_preserves_unknown_data(self):
        path = app.history_path(self.cfg)
        path.write_text('unknown\n{"timestamp":"2000-01-01"}\n', encoding="utf-8")
        app.append_history_entry(replace(self.cfg, history_days=7), {"raw": "new"})
        self.assertEqual(app.read_history_entries(self.cfg), [{"raw": "new"}])
        self.assertIn("unknown", path.read_text())

    def test_preferences_preserve_secrets_and_comments(self):
        path = self.folder / ".env"
        path.write_text("# personal\nLLM_API_KEY=dummy\nSAVE_AUDIO=1\n", encoding="utf-8")
        app.save_preferences(self.cfg, save_audio=False, input_device=2)
        self.assertEqual(path.read_text(), "# personal\nLLM_API_KEY=dummy\nSAVE_AUDIO=0\nINPUT_DEVICE=2\n")

    def test_history_retry_does_not_paste(self):
        with patch("app.refine_text", return_value="EDIT: revision"):
            result = app.retry_history(self.cfg, {"mode": "edit", "selected_text": "initial", "raw": "modify"})
        self.assertEqual(result, "revision")
        self.emit.assert_not_called()

    def test_codegen_and_reasoning_policy(self):
        cfg = replace(self.cfg, llm_reasoning_effort="none")
        with patch("app.make_openai_client") as client:
            create = client.return_value.chat.completions.create
            option = Mock(finish_reason="stop")
            option.message.content = "```python\ndef add(): pass\n```"
            create.return_value.choices = [option]
            self.assertEqual(app.refine_text("定义一个函数参数", cfg), "def add(): pass")
            self.assertEqual(create.call_args.kwargs["extra_body"], {"reasoning_effort": "none"})
            app.refine_text("test", cfg, mode_override="translate")
            self.assertIsNone(create.call_args.kwargs["extra_body"])
            option.finish_reason = "length"
            with self.assertRaises(ValueError):
                app.refine_text("test", cfg)

    def test_settings_pages_fit_window(self):
        with patch("app.sd.query_devices", return_value=[]):
            ui = app.StatusOverlay(self.cfg, Mock(), Mock(), lambda: [{"raw": "test"}], lambda: "Git", Mock())
            try:
                for page in ("输入", "术语表", "历史记录", "快捷键", "结果"):
                    ui.open_panel(page, "测试")
                    ui.root.update_idletasks()
                    self.assertLessEqual(ui.body.winfo_reqheight(), ui.panel.winfo_height(), page)
                    for widget in ui.body.winfo_children():
                        self.assertGreater(widget.winfo_height(), 1, page)
                for ui.state in ("ready", "recording", "processing", "error"):
                    ui.since = app.time.monotonic()
                    ui._draw()
                    self.assertGreater(len(ui.bar.find_all()), 4)
            finally:
                ui.close_panel()
                ui.root.destroy()

    def test_mimo_text_opt_in_reuses_only_mimo_endpoint(self):
        os.environ["MIMO_TEXT_MODEL"] = "mimo-v2.6-flash"
        with self.assertRaises(ValueError):
            app.Config.from_env()
        os.environ.update(ASR_PROVIDER="mimo", ASR_API_KEY="dummy", ASR_BASE_URL="https://example.org/v1")
        cfg = app.Config.from_env()
        self.assertEqual(cfg.llm_api_key, cfg.asr_api_key)
        self.assertEqual(cfg.llm_base_url, cfg.asr_base_url)
        self.assertEqual(cfg.llm_model, "mimo-v2.6-flash")
        self.assertIs(app.make_asr_client(cfg), app.make_openai_client(cfg))
        with patch("app.make_openai_client") as make:
            option = Mock(finish_reason="stop")
            option.message.content = "完成"
            create = make.return_value.chat.completions.create
            create.return_value.choices = [option]
            app.refine_text("测试", cfg)
            self.assertEqual(create.call_args.kwargs["extra_body"], {"thinking": {"type": "disabled"}})

    def test_local_fallback_stays_single_even_when_cloud_finishes_late(self):
        release, completed = threading.Event(), threading.Event()

        def slow(*args):
            release.wait(1)
            completed.set()
            return "delayed result"

        cfg = replace(self.cfg, dictation_budget=0.05, refine_glossary="派森=Python")
        self.asr.return_value = "嗯，派森。最后一步。"
        with patch("app.refine_text", side_effect=slow):
            start = time.monotonic()
            app.process_audio(self.path, cfg, self.status)
            elapsed = time.monotonic() - start
            release.set()
            self.assertTrue(completed.wait(1))
        self.assertLess(elapsed, 0.9)
        self.emit.assert_called_once_with("Python。\n\n最后一步。", cfg, None)
        entry = app.read_history_entries(cfg)[0]
        self.assertEqual(entry["error"], "TimeoutError")
        self.assertEqual(entry["delivery"], "Paste sent to original window")

    def test_zero_budget_skips_llm_except_for_special_modes(self):
        cfg = replace(self.cfg, dictation_budget=0.0)
        with patch("app.refine_text", return_value="answer") as cloud:
            self.assertEqual(app.interactive_refine("text", cfg, "", "auto", ""), "text")
            cloud.assert_not_called()
            self.assertEqual(app.interactive_refine("text", cfg, "", "ask", ""), "answer")

    def test_only_relevant_mappings_in_prompt(self):
        cfg = replace(self.cfg, refine_glossary="派森=Python;吉特=Git;其他词")
        prompt = app.build_system_prompt(cfg, "auto", "派森")
        self.assertIn("派森=Python", prompt)
        self.assertNotIn("吉特", prompt)
        self.assertNotIn("其他词", prompt)

    def test_native_window_identity_ignores_title(self):
        self.assertEqual(app.Win32Window(100, "a"), app.Win32Window(100, "b"))
        self.assertNotEqual(app.Win32Window(100, "a"), app.Win32Window(101, "a"))

    def test_dynamic_meter_for_high_background_and_silence(self):
        meter = VoiceMeter()
        for _ in range(100):
            quiet = meter.sample(0.045)
        loud = meter.sample(0.09)
        self.assertLess(quiet, 0.2)
        self.assertGreater(loud, 0.8)
        for _ in range(20):
            quiet = meter.sample(0)
        self.assertLess(quiet, 0.01)

    def test_tray_actions(self):
        open_page, exit_app = Mock(), Mock()
        icon = tray_icon(open_page, exit_app)
        icon.menu.items[1](icon)
        open_page.assert_called_once_with("历史记录")
        icon.menu.items[-1](icon)
        exit_app.assert_called_once()

    def test_overlay_visibility_and_nonactivation(self):
        ui = app.StatusOverlay(self.cfg, Mock(), Mock(), lambda: [], lambda: "", Mock())
        user = app.ctypes.windll.user32
        try:
            ui.root.update()
            self.assertFalse(user.IsWindowVisible(ui.hwnd))
            before = user.GetForegroundWindow()
            for state in ("recording", "processing", "done", "ready"):
                ui.state = state
                ui.since = time.monotonic()
                ui._draw()
                ui._visibility()
                ui.root.update()
                self.assertEqual(bool(user.IsWindowVisible(ui.hwnd)), state != "ready")
                self.assertEqual(user.GetForegroundWindow(), before)
        finally:
            ui.root.destroy()
