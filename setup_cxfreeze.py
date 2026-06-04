from pathlib import Path

from cx_Freeze import Executable, setup


ROOT = Path(__file__).resolve().parent
include_files = [
    (".env.example", ".env.example"),
    ("env.online-asr.example", "env.online-asr.example"),
    ("env.mimo-token-plan.example", "env.mimo-token-plan.example"),
    ("run_kouscribe_debug.bat", "run_kouscribe_debug.bat"),
]
if (ROOT / "models").exists():
    include_files.append(("models", "models"))


build_exe_options = {
    "build_exe": "dist-cxfreeze/kouscribe",
    "include_files": include_files,
    "packages": [
        "faster_whisper",
        "ctranslate2",
        "sounddevice",
        "keyboard",
        "openai",
        "pyautogui",
        "pyperclip",
        "dotenv",
    ],
    "excludes": ["test", "unittest"],
}


setup(
    name="kouscribe",
    version="0.1.0",
    description="KouScribe voice input tool",
    options={"build_exe": build_exe_options},
    executables=[Executable("app.py", target_name="kouscribe.exe")],
)
