import os
import tempfile
import unittest
from pathlib import Path

from app import (
    APP_DISPLAY_NAME,
    APP_NAME,
    APP_NAME_CN,
    APP_SLUG,
    Config,
    apply_text_mappings,
    build_system_prompt,
    combined_glossary,
    configured_snippets,
    find_snippet,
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


if __name__ == "__main__":
    unittest.main()
