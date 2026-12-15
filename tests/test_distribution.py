"""Exercise the public templates and packaging inputs without downloading weights."""

import os
import runpy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from dotenv import dotenv_values

from app import Config
from scripts import download_asr_model


ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def test_templates_do_not_depend_on_developer_environment(self):
        for template, provider in (
            (".env.example", "local"),
            ("env.online-asr.example", "openai"),
            ("env.mimo-token-plan.example", "mimo"),
        ):
            with self.subTest(template=template), patch.dict(os.environ, {}, clear=True):
                settings = dotenv_values(ROOT / template)
                for key in ("ASR_API_KEY", "LLM_API_KEY"):
                    self.assertFalse(settings[key])
                if provider != "local":
                    self.assertTrue(settings["ASR_BASE_URL"].startswith("https://"))
                    settings["ASR_API_KEY"] = "dummy"
                os.environ.update(settings)
                config = Config.from_env()
                self.assertEqual(config.asr_provider, provider)
                self.assertFalse(config.save_audio)
                self.assertEqual(config.hotkey_toggle, "right alt")
                if provider == "mimo":
                    self.assertEqual(config.llm_api_key, config.asr_api_key)
                    self.assertEqual(config.llm_base_url, config.asr_base_url)
                else:
                    self.assertFalse(config.llm_api_key)

    def test_download_uses_supported_sdk_arguments(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(
            download_asr_model, "snapshot_download", autospec=True
        ) as download, patch.object(sys, "argv", ["download_asr_model.py", "--model", "base", "--output", folder]):
            download_asr_model.main()
            params = download.call_args.kwargs
            self.assertEqual(params["repo_id"], "Systran/faster-whisper-base")
            self.assertIn("model.bin", params["allow_patterns"])
            self.assertNotIn("local_dir_use_symlinks", params)

    def test_manifest_only_packages_the_chosen_model_and_public_resources(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(
            os.environ, LUOZHI_BUILD_MODEL="small"
        ), patch.dict(sys.modules, {"cx_Freeze": Mock()}) as modules:
            root = Path(folder)
            script = root / "setup_cxfreeze.py"
            shutil.copyfile(ROOT / script.name, script)
            for relative in (
                ".env", "glossary.txt", "recordings/sample.wav", "history.jsonl",
                "ui/Panel.qml", "ui/Bar.qml", "ui/.env", "ui/test.txt", "ui/icons/LICENSE",
                "models/faster-whisper-base/model.bin", "models/faster-whisper-small/private.txt",
                "models/faster-whisper-small/config.json", "models/faster-whisper-small/model.bin",
                "models/faster-whisper-small/tokenizer.json", "models/faster-whisper-small/vocabulary.txt",
            ):
                path = root / relative
                path.parent.mkdir(exist_ok=True, parents=True)
                path.touch()
            runpy.run_path(str(script))
            executable = modules["cx_Freeze"].Executable.call_args.kwargs
            self.assertEqual(executable["target_name"], "Luozhi.exe")
            self.assertEqual(executable["icon"], "ui/luozhi.ico")
            options = modules["cx_Freeze"].setup.call_args.kwargs["options"]["build_exe"]
            files = {Path(dst).as_posix() for _, dst in options["include_files"]}
            self.assertEqual({f for f in files if f.startswith("models/")}, {
                "models/faster-whisper-small/" + name
                for name in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
            })
            self.assertTrue({"ui/Panel.qml", "ui/Bar.qml", "ui/icons/LICENSE", ".env.example",
                             "run_luozhi_debug.bat", "README.md", "docs/usage.md", "SECURITY.md"}.issubset(files))
            debug_script = (ROOT / "run_luozhi_debug.bat").read_text(encoding="utf-8")
            self.assertIn(executable["target_name"], debug_script)
            self.assertFalse(files.intersection({".env", "ui/.env", "ui/test.txt", "glossary.txt",
                                                 "recordings/sample.wav", "history.jsonl"}))
            (root / "models/faster-whisper-small/model.bin").unlink()
            with self.assertRaisesRegex(ValueError, "Incomplete Whisper"):
                runpy.run_path(str(script))
