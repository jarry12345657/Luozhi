from pathlib import Path

from cx_Freeze import Executable, setup


ROOT = Path(__file__).resolve().parent
include_files = [(".env.example", ".env.example"), ("run_typeless_debug.bat", "run_typeless_debug.bat")]
if (ROOT / "models").exists():
    include_files.append(("models", "models"))


build_exe_options = {
    "build_exe": "dist-cxfreeze/typeless-lite",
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
    name="typeless-lite",
    version="0.1.0",
    description="Minimal voice input tool",
    options={"build_exe": build_exe_options},
    executables=[Executable("app.py", target_name="typeless-lite.exe")],
)
