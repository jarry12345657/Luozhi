import os
from pathlib import Path

from cx_Freeze import Executable, setup


ROOT = Path(__file__).resolve().parent
include_files = [
    ("README.md", "README.md"),
    ("SECURITY.md", "SECURITY.md"),
    ("docs/usage.md", "docs/usage.md"),
    ("docs/luozhi-brand.png", "docs/luozhi-brand.png"),
    (".env.example", ".env.example"),
    ("env.online-asr.example", "env.online-asr.example"),
    ("env.mimo-token-plan.example", "env.mimo-token-plan.example"),
    ("run_luozhi_debug.bat", "run_luozhi_debug.bat"),
]
# Never copy an entire development directory: it may contain other models or personal data.
for pattern in ("Panel.qml", "Bar.qml", "landscape.png", "luozhi.svg", "luozhi.ico", "tray.png", "icons/*.svg", "icons/LICENSE"):
    for asset in (ROOT / "ui").glob(pattern):
        include_files.append((str(asset), str(asset.relative_to(ROOT))))

model_name = os.getenv("LUOZHI_BUILD_MODEL", "base")
model = ROOT / "models" / f"faster-whisper-{model_name}"
if model.is_dir():
    required = ("config.json", "model.bin", "tokenizer.json")
    vocab = ("vocabulary.txt", "vocabulary.json")
    if not all((model / f).is_file() for f in required) or not any((model / f).is_file() for f in vocab):
        raise ValueError(f"Incomplete Whisper model: {model.name}. Download it again before building.")
    for filename in (*required, *vocab, "preprocessor_config.json"):
        path = model / filename
        if path.is_file():
            include_files.append((str(path), str(path.relative_to(ROOT))))


build_exe_options = {
    "build_exe": os.getenv("LUOZHI_BUILD_DIR", "build/luozhi"),
    # Keep local checkout names and user paths out of packaged tracebacks.
    "replace_paths": [("*", ".")],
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
    version="0.3.3",
    description="Luozhi voice input tool",
    options={"build_exe": build_exe_options},
    executables=[Executable("app.py", target_name="Luozhi.exe", icon="ui/luozhi.ico")],
)
