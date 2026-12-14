"""Qt Quick desktop view. Audio and HTTP callbacks only post queue events."""

import queue
import sys
import time

import pyperclip
import sounddevice as sd
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow

from brand import APP_DISPLAY_NAME, APP_NAME, APP_NAME_CN, ASSETS
from desktop_ui import MESSAGES, MODES, VoiceMeter, key_label, tray_icon

PAGES = ["输入", "历史记录", "术语表", "快捷键", "结果"]


def index_or_default(values, value):
    return values.index(value) if value in values else 0


class QtStatus(QObject):
    changed = Signal()

    def __init__(self, config, dispatch, preferences, history, glossary, save_glossary, *, preview=False):
        super().__init__()
        self.app = QGuiApplication.instance() or QGuiApplication([sys.argv[0]])
        self.app.setApplicationDisplayName(APP_DISPLAY_NAME)
        self.app.setWindowIcon(QIcon(str(ASSETS / "luozhi.ico")))
        self.app.setQuitOnLastWindowClosed(False)
        self.config = config
        self.preview = preview
        self.dispatch = dispatch
        self.preferences = preferences
        self.read_entries = history
        self.read_terms = glossary
        self.write_terms = save_glossary
        self.events = queue.SimpleQueue()
        self.entries = []
        self.stream = None
        self.peak = 0.0
        self.state = "ready"
        self.since = time.monotonic()
        self.voice = VoiceMeter()
        self.levels = [0.0] * 21
        self.inputs = {None: "系统默认麦克风"}
        if not preview:
            try:
                for i, dev in enumerate(sd.query_devices()):
                    if dev["max_input_channels"] > 0:
                        self.inputs[i] = f'{i}   {dev["name"]}'
            except sd.PortAudioError:
                pass
        if config.input_device not in self.inputs:
            self.inputs[config.input_device] = f"{config.input_device}   设备不可用"
        self.langs = list(dict.fromkeys(["英语", "简体中文", "日语", "韩语", "法语", "德语", "西班牙语", config.translate_target]))
        self.days = sorted({0, 7, 30, 90, config.history_days})
        self.engine = QQmlApplicationEngine()
        self.engine.rootContext().setContextProperty("backend", self)
        for filename in ("Panel.qml", "Bar.qml"):
            self.engine.load(QUrl.fromLocalFile(str(ASSETS / filename)))
        windows = self.engine.rootObjects()
        if len(windows) != 2 or not all(isinstance(w, QQuickWindow) for w in windows):
            raise RuntimeError("Qt Quick components did not load")
        self.panel, self.bar = windows
        self.timer = QTimer(self)
        self.timer.setInterval(35)
        self.timer.timeout.connect(self.tick)

    brand = Property(str, lambda s: APP_NAME_CN, constant=True)
    english = Property(str, lambda s: APP_NAME, constant=True)
    shortcut = Property(str, lambda s: key_label(s.config.hotkey_toggle or s.config.hotkey_start), constant=True)
    devices = Property("QStringList", lambda s: list(s.inputs.values()), constant=True)
    deviceIndex = Property(int, lambda s: list(s.inputs).index(s.config.input_device), notify=changed)
    styles = Property("QStringList", lambda s: list(MODES.values()), constant=True)
    styleIndex = Property(int, lambda s: index_or_default(list(MODES), s.config.refine_mode), notify=changed)
    languages = Property("QStringList", lambda s: s.langs, constant=True)
    languageIndex = Property(int, lambda s: s.langs.index(s.config.translate_target), notify=changed)
    retention = Property("QStringList", lambda s: [f"{n} 天" if n else "不限" for n in s.days], constant=True)
    daysIndex = Property(int, lambda s: s.days.index(s.config.history_days), notify=changed)
    keepAudio = Property(bool, lambda s: s.config.save_audio, notify=changed)
    keepHistory = Property(bool, lambda s: s.config.save_history, notify=changed)
    paste = Property(bool, lambda s: s.config.paste_after_refine, notify=changed)
    asr = Property(str, lambda s: s.config.asr_model, constant=True)
    llm = Property(str, lambda s: s.config.llm_model if s.config.llm_api_key else "本地术语替换", constant=True)

    @Property("QVariantList", constant=True)
    def keys(self):
        cfg = self.config
        pairs = [
            ("听写 / 完成", cfg.hotkey_toggle), ("开始", cfg.hotkey_start), ("停止", cfg.hotkey_stop),
            ("提问 / 编辑选区", cfg.hotkey_edit_selection), ("语音翻译", cfg.hotkey_translate),
            ("放弃录音", "esc"), ("退出", cfg.hotkey_exit),
        ]
        return [{"label": label, "value": key_label(value)} for label, value in pairs if value]

    @Slot(int, int, int, int, bool, bool, bool, result=str)
    def save(self, device, style, lang, days, history, audio, paste):
        try:
            self.config = self.preferences(
                input_device=list(self.inputs)[device], refine_mode=list(MODES)[style],
                translate_target=self.langs[lang], history_days=self.days[days], save_history=history,
                save_audio=audio, paste_after_refine=paste,
            )
            self.changed.emit()
            return "已保存设置"
        except (IndexError, ValueError, OSError):
            return "设置保存失败"

    @Slot(result=str)
    def glossary(self):
        return self.read_terms()

    @Slot(str, result=bool)
    def saveGlossary(self, text):
        try:
            if not self.config.refine_glossary_file:
                self.config = self.preferences(refine_glossary_file="glossary.txt")
            self.write_terms(text)
            return True
        except OSError:
            return False

    @Slot(result="QVariantList")
    def history(self):
        self.entries = self.read_entries()[::-1]
        rows = []
        for i, entry in enumerate(self.entries):
            timings = entry.get("timings", {})
            raw = entry.get("raw", "")
            refined = entry.get("refined", "")
            title = (refined or raw).replace("\n", " ")[:24]
            rows.append({
                "id": i, "label": entry.get("timestamp", "")[5:16].replace("T", " ") + "    " + title,
                "time": f"识别 {timings.get('asr', 0):.2f}s    整理 {timings.get('refine', 0):.2f}s",
                "raw": raw, "refined": refined,
            })
        return rows

    @Slot(int)
    def retry(self, index):
        if 0 <= index < len(self.entries):
            self.dispatch("retry", self.entries[index])

    @Slot(str, result=str)
    def copy(self, text):
        try:
            pyperclip.copy(text)
            return "已复制"
        except pyperclip.PyperclipException:
            return "剪贴板不可用"

    @Slot(str)
    def command(self, action):
        if action == "panel":
            self.panel.present(0, "")
        else:
            self.dispatch(action)

    @Slot(int, result=bool)
    def meter(self, device):
        if self.stream is not None:
            self.stream.close()
            self.stream = None
        if device < 0 or self.preview:
            return True
        if self.state in {"recording", "processing"}:
            return False
        meter = VoiceMeter()

        def audio(data, frames, timing, status):
            self.peak = meter.sample(float(data.std()))

        try:
            self.stream = sd.InputStream(samplerate=16000, device=list(self.inputs)[device],
                                         channels=1, dtype="float32", callback=audio)
            self.stream.start()
            return True
        except (ValueError, sd.PortAudioError):
            self.meter(-2)
            return False

    def set_level(self, level):
        self.events.put(("volume", level))

    def set_state(self, state, detail=""):
        self.events.put(("state", (state, detail)))

    def show_result(self, text):
        self.events.put(("result", text))

    def tick(self):
        # Only this GUI-thread timer touches QML objects. Worker callbacks enqueue
        # plain data so slow recognition never blocks animation or tray navigation.
        if self.stream is not None:
            self.panel.setProperty("level", self.peak)
        while not self.events.empty():
            event, value = self.events.get()
            if event == "panel":
                self.panel.present(PAGES.index(value), "")
            elif event == "result":
                self.panel.present(4, value)
            elif event == "volume":
                self.levels = self.levels[1:] + [self.voice.sample(value)]
                self.bar.setProperty("levels", self.levels)
            else:
                state, detail = value
                if self.state != state:
                    self.since = time.monotonic()
                self.state = state
                if state == "recording":
                    self.panel.endTest()
                    self.levels = [0.0] * 21
                    self.voice = VoiceMeter()
                    self.bar.setProperty("levels", self.levels)
                self.bar.setProperty("labelText", MESSAGES.get(detail, detail))
                self.bar.setProperty("stateName", state)
        elapsed = int(time.monotonic() - self.since)
        if self.state in {"recording", "processing"}:
            self.bar.setProperty("elapsed", f"{elapsed//60:02}:{elapsed%60:02}")
        elif self.state in {"done", "error"} and elapsed >= (3 if self.state == "error" else 1):
            self.state = "ready"
            self.bar.setProperty("stateName", self.state)

    def run_until(self, stopped):
        tray = tray_icon(lambda page: self.events.put(("panel", page)), stopped.set)
        tray.run_detached()
        self.timer.timeout.connect(lambda: self.app.quit() if stopped.is_set() else None)
        self.timer.start()
        try:
            self.app.exec()
        finally:
            self.timer.stop()
            self.meter(-2)
            tray.stop()
