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
        sc = {"right alt": 56, "alt": 56, "right shift": 54, "left shift": 42, "space": 57,
              "esc": 1, "!": 2, "1": 2, "a": 30, "tab": 15}.get(name, 0)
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

    def test_shifted_key_with_different_release_name_does_not_block_alt(self):
        with patch("shortcuts._still_down") as check:
            self.key("left shift")
            self.key("!")
            self.key("left shift", False)
            self.key("1", False)
            self.key("right alt")
            self.key("right alt", False)
            check.assert_not_called()
        self.assertEqual(self.actions, ["toggle"])

    def test_missing_key_up_recovers_on_the_next_gesture(self):
        self.key("a")
        with patch("shortcuts._still_down", return_value=False) as check:
            for _ in range(2):
                self.key("right alt")
                self.key("right alt", False)
            check.assert_called_once_with(30, "a")
        self.assertEqual(self.actions, ["toggle", "toggle"])

    def test_real_held_key_before_alt_is_not_forgotten(self):
        with patch("shortcuts._still_down", return_value=True):
            for key in ("a", "left shift", "alt"):
                self.key(key)
                self.key("right alt")
                self.key("right alt", False)
                self.key(key, False)
            self.key("right shift")
            self.key("right alt")
            self.key("right alt", False)
            self.key("right shift", False)
        self.assertEqual(self.actions, ["translate"])

    def test_lost_chord_release_does_not_send_an_old_edit(self):
        self.key("right alt")
        self.key("space")
        self.key("right alt", False)
        with patch("shortcuts._still_down", return_value=False):
            self.key("right alt")
            self.key("right alt", False)
        self.assertEqual(self.actions, ["toggle"])
        self.assertTrue(self.key("space"))
        self.assertTrue(self.key("space", False))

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

    def test_malformed_history_does_not_hide_new_records(self):
        path = app.history_path(self.cfg)
        path.write_bytes(b'{"raw":"ok","timings":{"asr":"bad"}}\n{"raw":null}\n'
                         b'{"raw":"ignored","refined":[]}\n{"raw":"interrupted\xff')
        app.append_history_entry(replace(self.cfg, history_days=7), {"raw": "next"})
        self.assertEqual(app.read_history_entries(self.cfg), [{"raw": "ok"}, {"raw": "next"}])
        self.assertEqual(app.read_history_entries(self.cfg, 1), [{"raw": "next"}])
        self.assertIn(b'interrupted\xff\n', path.read_bytes())

    def test_empty_history_and_nonpositive_duration_do_not_start_hooks(self):
        with patch("app.setup_logging"), patch("app.run_hotkey_loop") as hooks, patch("sys.stderr", StringIO()):
            for args in (["--history", "0"], ["--once", "-1"], ["--once", "nan"], ["--mode", "chat"]):
                with patch("sys.argv", ["app.py", *args]), self.assertRaises(SystemExit):
                    app.main()
            hooks.assert_not_called()

    def test_once_forwards_mode_to_processing(self):
        with patch("app.Recorder") as recorder, patch("app.time.sleep"), patch("app.process_audio") as process:
            recorder.return_value.stop.return_value = self.path
            app.record_once(2, self.cfg, "notes")
            self.assertEqual(process.call_args.kwargs["mode_override"], "notes")

    def test_bom_files_and_relative_model_path(self):
        path = self.folder / ".env"
        path.write_text("SAVE_AUDIO=0\n", encoding="utf-8-sig")
        app.save_preferences(self.cfg, save_audio=True)
        self.assertEqual(path.read_text(encoding="utf-8"), "SAVE_AUDIO=1\n")
        glossary = self.folder / "words.txt"
        glossary.write_text("派森=Python", encoding="utf-8-sig")
        cfg = replace(self.cfg, refine_glossary_file=glossary.name, llm_api_key="")
        self.assertEqual(app.refine_text("嗯，派森", cfg), "Python")
        with patch.dict(os.environ, ASR_MODEL_PATH="models/local"):
            self.assertEqual(app.resolve_local_asr_model("base"), str(self.folder / "models/local"))

    def test_mimo_truncated_or_filtered_asr_is_not_accepted(self):
        with patch("app.make_asr_client") as client:
            choice = Mock()
            choice.message.content = "partial"
            client.return_value.chat.completions.create.return_value.choices = [choice]
            for reason in ("length", "content_filter", "tool_calls"):
                choice.finish_reason = reason
                with self.assertRaisesRegex(RuntimeError, "Incomplete ASR"):
                    app.transcribe_mimo(self.path, self.cfg)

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

    def test_dictation_is_data_not_a_conversation(self):
        cfg = replace(self.cfg, llm_model="mimo-v2.6-flash")
        with patch("app.make_openai_client") as make:
            choice = Mock(finish_reason="stop")
            create = make.return_value.chat.completions.create
            create.return_value.choices = [choice]
            raw = "嗯，你帮我看一下这个方案，保留青简这个名字。"
            choice.message.content = "可以，我先给你做个方案，名字我再想。"
            self.assertEqual(app.refine_text(raw, cfg, mode_override="auto"), raw[2:])
            messages = create.call_args.kwargs["messages"]
            self.assertIn("校对", messages[0]["content"])
            self.assertTrue(messages[1]["content"].endswith('"' + raw + '"'))
            self.assertEqual(app.refine_text(raw, cfg, mode_override="ask"), choice.message.content)
            self.assertEqual(create.call_args.kwargs["messages"][1]["content"], raw)

    def test_detect_new_speaker_without_rejecting_the_original_speaker(self):
        self.assertTrue(app.looks_like_reply("帮我看一下报错", "好的，我来检查。"))
        self.assertTrue(app.looks_like_reply("为什么打不开？", "原因是连接超时。"))
        self.assertFalse(app.looks_like_reply("嗯，我先检查接口。", "我先检查接口。"))
        self.assertFalse(app.looks_like_reply("你看一下这个行不行？", "你看看这个可以吗？"))
        self.assertFalse(app.looks_like_reply("好的，我会尽快处理。", "好的，我会尽快处理。"))

    def test_silent_replies_and_appended_answers_are_not_dictation(self):
        cases = [
            ("你帮我把页面改一下", "好，页面我来改，先看当前代码结构。"),
            ("麻烦你调整一下按钮，你觉得可以吗？", "我看了你的页面，按钮可以用蓝色，怎么样？"),
            ("帮忙找找图标的设计方案", "建议使用圆形图标，保持简洁。"),
            ("请检查一下接口", "接口已检查，运行正常。"),
            ("能不能帮忙优化一下输入框", "可以，使用圆角和阴影。"),
            ("请设计一个图标，页面保持不变。", "请设计一个图标，页面保持不变。下面是三种方案。"),
            ("你觉得现有的列表布局合适吗？", "你觉得现有列表布局合适吗？整体布局确实比较拥挤。"),
            ("为什么加载失败？", "为什么加载失败？网络超时。"),
            ("需要保留原标题和图标，其他按钮也不要动。", "所有设计稿均已提交。"),
        ]
        for raw, response in cases:
            with self.subTest(raw=raw):
                self.assertTrue(app.looks_like_reply(raw, response))

    def test_safe_formatting_keeps_the_speakers_own_words(self):
        cases = [
            ("嗯，接口已检查，我来处理剩下的问题。", "接口已检查，我来处理剩下的问题。"),
            ("呃，你帮我看下这个页面，能不能再调整一下呀", "你帮我看一下这个页面，还能调整吗？"),
            ("请检查git分支然后运行python脚本", "请检查 Git 分支，然后运行 Python 脚本。"),
            ("我觉得现有的界面很漂亮。另外还需要一套图标。", "我觉得现有界面很漂亮。\n\n另外，还需要一套图标。"),
        ]
        for raw, result in cases:
            with self.subTest(raw=raw):
                self.assertFalse(app.looks_like_reply(raw, result))

    def test_rejected_reply_never_reaches_paste_or_history(self):
        cfg = replace(self.cfg, refine_glossary="派森=Python", save_history=True)
        self.asr.return_value = "嗯，帮忙检查派森脚本，能不能加个参数"
        expected = "帮忙检查Python脚本，能不能加个参数"
        with patch("app.make_openai_client") as make:
            choice = Mock(finish_reason="stop")
            choice.message.content = "脚本已检查，参数我来加。"
            create = make.return_value.chat.completions.create
            create.return_value.choices = [choice]
            app.process_audio(self.path, cfg, self.status, mode_override="code")
            create.assert_called_once()
            self.assertIn("当前模式：prompt", create.call_args.kwargs["messages"][0]["content"])
        self.emit.assert_called_once_with(expected, cfg, None)
        entry, = app.read_history_entries(cfg)
        self.assertEqual(entry["raw"], self.asr.return_value)
        self.assertEqual(entry["refined"], expected)

    def test_code_profile_does_not_execute_an_ordinary_request(self):
        raw = "你帮我看一下这个函数怎么改？"
        with patch("app.make_openai_client") as make:
            choice = Mock(finish_reason="stop")
            choice.message.content = "我会先改这个函数。"
            create = make.return_value.chat.completions.create
            create.return_value.choices = [choice]
            self.assertEqual(app.refine_text(raw, self.cfg, mode_override="code"), raw)
            self.assertIn("当前模式：prompt", create.call_args.kwargs["messages"][0]["content"])

    def test_paste_preference_preserves_the_rest(self):
        path = self.folder / ".env"
        path.write_text("PASTE_AFTER_REFINE=1\nSAVE_HISTORY=1\n", encoding="utf-8")
        cfg = app.save_preferences(self.cfg, paste_after_refine=False)
        self.assertFalse(cfg.paste_after_refine)
        self.assertEqual(path.read_text(), "PASTE_AFTER_REFINE=0\nSAVE_HISTORY=1\n")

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
