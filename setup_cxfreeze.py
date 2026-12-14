import os
from pathlib import Path

from cx_Freeze import Executable, setup


ROOT = Path(__file__).resolve().parent
include_files = [
    ("ui", "ui"),
    (".env.example", ".env.example"),
    ("env.online-asr.example", "env.online-asr.example"),
    ("env.mimo-token-plan.example", "env.mimo-token-plan.example"),
    ("run_kouscribe_debug.bat", "run_kouscribe_debug.bat"),
]
if (ROOT / "models").exists():
    for model in (ROOT / "models").glob("faster-whisper-*"):
        for path in model.iterdir():
            if path.is_file() and path.suffix in {".bin", ".json", ".txt", ".model"}:
                include_files.append((str(path), str(path.relative_to(ROOT))))


build_exe_options = {
    "build_exe": os.getenv("KOUSCRIBE_BUILD_DIR", "build/kouscribe"),
    "include_files": include_files,
    "packages": [
        "faster_whisper",
        "ctranslate2",
        "sounddevice",
        "keyboard",
        "openai",
        "pyautogui",
        "pyperclip",
        "pystray",
        "dotenv",
    ],
    "excludes": ["test", "unittest"],
}


setup(
    name="Luozhi",
    version="0.3.1",
    description="Luozhi voice input tool",
    options={"build_exe": build_exe_options},
    executables=[Executable("app.py", target_name="kouscribe.exe", icon="ui/luozhi.ico")],
)
