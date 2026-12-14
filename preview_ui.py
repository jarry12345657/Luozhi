"""Open the Luozhi design preview with synthetic content and no live API calls."""

import argparse
import math
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFontDatabase, QGuiApplication

from app import Config
from qt_ui import QtStatus


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", type=Path)
    args = parser.parse_args()
    app = QGuiApplication([sys.argv[0]])
    if args.render and app.platformName() == "offscreen":
        for name in ("msyh.ttc", "msyhbd.ttc", "STKAITI.TTF", "georgia.ttf", "consola.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / name))
    cfg = replace(Config.from_env(), asr_model="mimo-v2.5-asr", llm_model="mimo-v2.6-flash",
                  llm_api_key="preview", input_device=None, refine_mode="auto", history_days=30)
    terms = ["派森=Python\n吉特=Git\n接口文档\nKubernetes"]
    rows = [{
        "timestamp": "2026-12-14T14:08:00",
        "raw": "嗯，你先帮我看一下，呃，这个接口是不是重复请求了？然后，先别改代码，给我看一下原因。",
        "refined": "你先帮我看一下，这个接口是不是重复请求了？\n\n先别改代码，给我看一下原因。",
        "timings": {"asr": 0.78, "refine": 1.15},
    }]

    def save(**changes):
        nonlocal cfg
        cfg = replace(cfg, **changes)
        return cfg

    def dispatch(action, value=None):
        if action == "retry":
            ui.show_result(value["refined"])
        else:
            ui.set_state("done", "预览结束")

    ui = QtStatus(cfg, dispatch, save, lambda: rows, lambda: terms[0],
                  lambda text: terms.__setitem__(0, text), preview=True)
    ui.panel.present(0, "")
    ui.app.setQuitOnLastWindowClosed(False)
    ui.timer.start()
    if not args.render:
        def animate():
            if not ui.panel.isVisible():
                ui.app.quit()
            if ui.panel.property("testing"):
                ui.panel.setProperty("level", 0.6 + 0.35 * math.sin(time.monotonic() * 5))
        ui.timer.timeout.connect(animate)
    else:
        args.render.mkdir(parents=True, exist_ok=True)
        ui.panel.resize(908, 652)
        ui.set_state("recording", "正在听写")
        ui.tick()
        ui.bar.setProperty("levels", [0.12, 0.28, 0.56, 0.84, 0.69, 0.35, 0.22, 0.52, 0.83, 0.98, 0.41,
                                      0.24, 0.66, 0.86, 0.55, 0.28, 0.12, 0.35, 0.69, 0.39, 0.15])
        ui.bar.setProperty("elapsed", "00:12")
        ui.timer.stop()
        ui.panel.setProperty("testing", True)
        ui.panel.setProperty("level", 0.86)
        names = ["input", "history", "terms", "keys", "result"]

        def render(i=0):
            if i == 0:
                ui.bar.grabWindow().save(str(args.render / "bar.png"))
            ui.panel.grabWindow().save(str(args.render / (names[i] + ".png")))
            if i + 1 < len(names):
                ui.panel.present(i + 1, "处理结果预览")
                QTimer.singleShot(160, lambda: render(i + 1))
            else:
                ui.app.exit(0)
        QTimer.singleShot(450, render)
        QTimer.singleShot(30000, lambda: ui.app.exit(1))
    return ui.app.exec()


if __name__ == "__main__":
    sys.exit(main())
