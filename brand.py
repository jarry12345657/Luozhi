"""Luozhi display identity and packaged UI assets."""

import sys
from pathlib import Path

APP_NAME = "Luozhi"
APP_NAME_CN = "落纸"
APP_DISPLAY_NAME = f"{APP_NAME_CN} · {APP_NAME}"
ASSETS = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent / "ui"
