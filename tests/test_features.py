import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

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
        self.assertEqual(APP_NAME, "KouScribe")
        self.assertEqual(APP_NAME_CN, "口述栈")
        self.assertEqual(APP_SLUG, "kouscribe")
        self.assertIn("KouScribe", APP_DISPLAY_NAME)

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


if __name__ == "__main__":
    unittest.main()
