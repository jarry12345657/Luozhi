import os
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app import (
    APP_DISPLAY_NAME,
    APP_NAME,
    APP_NAME_CN,
    APP_SLUG,
    Config,
    apply_text_mappings,
    audio_data_url,
    build_asr_extra_body,
    build_mimo_extra_body,
    build_system_prompt,
    combined_glossary,
    configured_snippets,
    emit_text,
    extract_transcription_text,
    find_snippet,
    make_asr_client,
    parse_key_value_entries,
    resolve_refine_mode,
)


class FeatureConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_env = os.environ.copy()
        os.environ.clear()
        os.environ.update(
            {
                "LLM_API_KEY": "",
                "REFINE_GLOSSARY": "三电=3D；包存=保存",
                "SNIPPETS": "插入日报=今日完成：\\n\\n明日计划：",
                "APP_PROFILE_RULES": "Code=code;微信=chat",
                "REFINE_MODE": "auto",
            }
        )

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._old_env)

    def test_glossary_mappings_apply(self) -> None:
        config = Config.from_env()
        mappings = parse_key_value_entries(combined_glossary(config))
        self.assertEqual(apply_text_mappings("基于三电，先包存", mappings), "基于3D，先保存")

    def test_snippet_match(self) -> None:
        config = Config.from_env()
        self.assertEqual(configured_snippets(config)[0][0], "插入日报")
        self.assertIn("今日完成", find_snippet("帮我插入日报模板", config))

    def test_mode_prompt_contains_code_instruction(self) -> None:
        config = Config.from_env()
        prompt = build_system_prompt(config, "code")
        self.assertIn("当前模式：code", prompt)
        self.assertIn("代码", prompt)

    def test_app_profile_resolves_mode(self) -> None:
        config = Config.from_env()
        self.assertEqual(resolve_refine_mode(config, active_app_title="Visual Studio Code"), "code")
        self.assertEqual(resolve_refine_mode(config, active_app_title="微信"), "chat")
        self.assertEqual(resolve_refine_mode(config, active_app_title="Untitled"), "auto")

    def test_file_backed_glossary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            glossary = Path(tmp) / "glossary.txt"
            glossary.write_text("恩西=NC", encoding="utf-8")
            os.environ["REFINE_GLOSSARY_FILE"] = str(glossary)
            config = Config.from_env()
            mappings = parse_key_value_entries(combined_glossary(config))
            self.assertEqual(apply_text_mappings("恩西文件", mappings), "NC文件")

    def test_branding_constants(self) -> None:
        self.assertEqual(APP_NAME, "Luozhi")
        self.assertEqual(APP_NAME_CN, "落纸")
        self.assertEqual(APP_SLUG, "kouscribe")
        self.assertIn("Luozhi", APP_DISPLAY_NAME)

    def test_online_asr_config(self) -> None:
        os.environ["ASR_PROVIDER"] = "openai"
        os.environ["ASR_BASE_URL"] = "https://api.senseaudio.cn/v1"
        os.environ["ASR_API_KEY"] = "test-asr-key"
        os.environ["ASR_MODEL"] = "senseaudio-asr-lite-1.5-260319"
        os.environ["ASR_TIMEOUT_SECONDS"] = "45"
        config = Config.from_env()
        self.assertEqual(config.asr_provider, "openai")
        self.assertEqual(config.asr_base_url, "https://api.senseaudio.cn/v1")
        self.assertEqual(config.asr_api_key, "test-asr-key")
        self.assertEqual(config.asr_model, "senseaudio-asr-lite-1.5-260319")
        self.assertEqual(config.asr_timeout_seconds, 45)

    def test_asr_extra_body_combines_hotwords(self) -> None:
        os.environ["ASR_EXTRA_BODY"] = '{"enable_punctuation":true}'
        os.environ["ASR_HOTWORDS"] = "git,Python,接口"
        config = Config.from_env()
        self.assertEqual(
            build_asr_extra_body(config),
            {"enable_punctuation": True, "hotwords": "git,Python,接口"},
        )

    def test_extract_transcription_text(self) -> None:
        self.assertEqual(extract_transcription_text("  hello  "), "hello")
        self.assertEqual(extract_transcription_text({"text": "你好"}), "你好")
        self.assertEqual(extract_transcription_text(SimpleNamespace(text="接口")), "接口")

    def test_malformed_asr_does_not_turn_into_dictation(self) -> None:
        self.assertEqual(extract_transcription_text(SimpleNamespace(text="")), "")
        for response in (None, {"error": "no speech"}, {"text": None}, SimpleNamespace(text=["words"])):
            with self.subTest(response=response), self.assertRaises(ValueError):
                extract_transcription_text(response)

    def test_missing_asr_endpoint_never_uses_text_endpoint(self) -> None:
        config = replace(Config.from_env(), asr_provider="mimo", asr_api_key="test-asr-key",
                         llm_base_url="https://text.example.org/v1", llm_api_key="test-llm-key")
        with patch("app.shared_client") as client, self.assertRaisesRegex(ValueError, "ASR_BASE_URL"):
            make_asr_client(config)
        client.assert_not_called()
        self.assertNotIn("test-asr-key", repr(config))
        self.assertNotIn("test-llm-key", repr(config))

    def test_same_explicit_endpoint_may_share_text_key(self) -> None:
        config = replace(Config.from_env(), asr_provider="openai", asr_base_url="https://test.example.org/v1/",
                         llm_base_url="https://test.example.org/v1", llm_api_key="dummy")
        with patch("app.shared_client") as client:
            make_asr_client(config)
            client.assert_called_once_with("dummy", config.asr_base_url, config.llm_max_retries)

    def test_online_asr_requires_dedicated_key_for_different_base_url(self) -> None:
        os.environ["ASR_PROVIDER"] = "openai"
        os.environ["ASR_BASE_URL"] = "https://api.senseaudio.cn/v1"
        os.environ["LLM_BASE_URL"] = "https://token.sensenova.cn/v1"
        os.environ["LLM_API_KEY"] = "test-llm-key"
        config = Config.from_env()
        with self.assertRaisesRegex(RuntimeError, "ASR_API_KEY"):
            make_asr_client(config)

    def test_mimo_asr_config_and_options(self) -> None:
        os.environ["ASR_PROVIDER"] = "mimo"
        os.environ["ASR_BASE_URL"] = "https://api.xiaomimimo.com/v1"
        os.environ["ASR_API_KEY"] = "test-mimo-key"
        os.environ["ASR_MODEL"] = "mimo-v2.5-asr"
        os.environ["ASR_LANGUAGE"] = "auto"
        config = Config.from_env()
        self.assertEqual(config.asr_provider, "mimo")
        self.assertEqual(config.asr_model, "mimo-v2.5-asr")
        self.assertEqual(build_mimo_extra_body(config), {"asr_options": {"language": "auto"}})

    def test_mimo_extra_body_preserves_explicit_language(self) -> None:
        os.environ["ASR_LANGUAGE"] = "auto"
        os.environ["ASR_EXTRA_BODY"] = '{"asr_options":{"language":"zh"}}'
        config = Config.from_env()
        self.assertEqual(build_mimo_extra_body(config), {"asr_options": {"language": "zh"}})

    def test_audio_data_url(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "sample.wav"
            audio.write_bytes(b"RIFF-test")
            self.assertEqual(audio_data_url(audio), "data:audio/wav;base64,UklGRi10ZXN0")


class OutputDeliveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = replace(Config.from_env(), copy_after_refine=True, paste_after_refine=True)
        self.target = SimpleNamespace(handle=1, title="Editor")
        self.other_window = SimpleNamespace(handle=2, title="Editor")
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stdout(StringIO()))
        self.active_window = stack.enter_context(patch("app.get_active_window"))
        self.clipboard_copy = stack.enter_context(patch("app.pyperclip.copy"))
        self.hotkey = stack.enter_context(patch("app.pyautogui.hotkey"))

    def test_paste_to_original_window_uses_clipboard_even_in_paste_only_mode(self) -> None:
        self.active_window.return_value = self.target
        config = replace(self.config, copy_after_refine=False)
        self.assertEqual(emit_text("result", config, self.target), "Paste sent to original window")
        self.clipboard_copy.assert_called_once_with("result")
        self.hotkey.assert_called_once_with("ctrl", "v")

    def test_other_window_with_same_title_only_gets_clipboard_fallback(self) -> None:
        self.active_window.return_value = self.other_window
        self.assertEqual(emit_text("result", self.config, self.target), "Original window not active. Copied.")
        self.clipboard_copy.assert_called_once_with("result")
        self.hotkey.assert_not_called()

    def test_window_change_during_clipboard_write_skips_paste(self) -> None:
        self.active_window.side_effect = [self.target, self.other_window]
        self.assertEqual(emit_text("result", self.config, self.target), "Original window not active. Copied.")
        self.clipboard_copy.assert_called_once_with("result")
        self.hotkey.assert_not_called()

    def test_missing_target_in_paste_only_mode_uses_console(self) -> None:
        config = replace(self.config, copy_after_refine=False)
        self.assertEqual(emit_text("result", config), "Original window not active. See console.")
        self.clipboard_copy.assert_not_called()
        self.hotkey.assert_not_called()

    def test_copy_only_mode_does_not_check_window_or_send_paste(self) -> None:
        config = replace(self.config, paste_after_refine=False)
        self.assertEqual(emit_text("result", config), "Copied to clipboard")
        self.clipboard_copy.assert_called_once_with("result")
        self.active_window.assert_not_called()
        self.hotkey.assert_not_called()


if __name__ == "__main__":
    unittest.main()
