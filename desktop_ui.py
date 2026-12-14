"""Tk stays on the main thread; audio and inference only enqueue updates."""

import ctypes
import math
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk

import pyperclip
import sounddevice as sd

DARK = "#192125"
MINT = "#68ebbc"
INK = "#182729"
MUTED = "#526967"
GREEN = "#006e56"
PAPER = "#ffffff"
FONT = "Microsoft YaHei UI"
MODES = {
    "auto": "跟随应用", "plain": "普通文本", "prompt": "编程需求", "code": "口述代码",
    "notes": "笔记", "formal": "正式", "chat": "聊天", "email": "邮件", "translate_en": "译成英文",
}
MESSAGES = {
    "Paste sent to original window": "已发送粘贴",
    "Original window not active. Copied.": "窗口变化 · 已复制",
    "Original window not active. See console.": "窗口变化 · 未粘贴",
    "Copied to clipboard": "已复制到剪贴板",
    "Result in console": "已输出到控制台",
}


def key_label(key):
    return key.title().replace("Right ", "右 ").replace("Space", "空格").replace("+", " + ") or "未启用"


class VoiceMeter:
    """Follow background noise slowly, but show changes in speech immediately."""

    def __init__(self):
        self.floor = None
        self.peak = 0.012
        self.level = 0.0

    def sample(self, rms):
        if self.floor is None:
            self.floor = min(rms, 0.025)
        self.floor += (rms - self.floor) * (0.36 if rms < self.floor else 0.025)
        self.peak = max(rms, self.peak * 0.965, self.floor + 0.009)
        signal = max(0.0, rms - self.floor - 0.001) / (self.peak - self.floor)
        self.level = max(signal ** 0.75, self.level * 0.70)
        return self.level


def tray_icon(open_page, exit_app):
    import pystray
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((1, 1, 62, 62), 16, fill=DARK)
    for x, height in zip((12, 22, 32, 42, 52), (6, 14, 22, 11, 7)):
        draw.rounded_rectangle((x-3, 32-height, x+3, 32+height), 3, fill=MINT)
    item = pystray.MenuItem
    menu = pystray.Menu(
        item("输入设置", lambda: open_page("输入"), default=True),
        item("历史记录", lambda: open_page("历史记录")),
        item("术语表", lambda: open_page("术语表")),
        item("快捷键", lambda: open_page("快捷键")),
        pystray.Menu.SEPARATOR,
        item("退出口述栈", exit_app),
    )
    return pystray.Icon("KouScribe", image, "口述栈 · KouScribe", menu)


class StatusOverlay:
    def __init__(self, config, dispatch, preferences, history, glossary, save_glossary):
        self.config = config
        self.dispatch = dispatch
        self.preferences = preferences
        self.history = history
        self.glossary = glossary
        self.save_glossary = save_glossary
        self.updates = queue.SimpleQueue()
        self.state = "ready"
        self.detail = ""
        self.since = 0
        self.levels = [0.0] * 25
        self.voice = VoiceMeter()
        self.panel = self.mic = None
        self.peak = 0
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("KouScribe")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", "#010203")
        self.bar = tk.Canvas(self.root, bg="#010203", highlightthickness=0)
        self.bar.pack(fill="both", expand=True)
        self.scale = max(1.0, min(self.root.winfo_fpixels("1i") / 96, self.root.winfo_screenheight()/630))
        self.width = round(324 * self.scale)
        x, y = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"{self.width}x{round(52*self.scale)}+{(x-self.width)//2}+{max(0,y-round(126*self.scale))}")
        self.bar.bind("<ButtonPress-1>", self._press)
        self.bar.bind("<B1-Motion>", self._move)
        self.bar.bind("<ButtonRelease-1>", self._release)
        self.bar.bind("<Button-3>", lambda _: self.open_panel())
        self.bar.bind("<Motion>", self._hover)
        self.visible = False
        self.root.attributes("-alpha", 0)
        self.root.deiconify()
        self.root.update_idletasks()
        # WS_EX_NOACTIVATE keeps microphone clicks from moving the caret.
        user = ctypes.windll.user32
        user.GetParent.restype = ctypes.c_void_p
        self.hwnd = ctypes.c_void_p(user.GetParent(self.root.winfo_id()))
        user.SetWindowLongW(self.hwnd, -20, user.GetWindowLongW(self.hwnd, -20) | 0x08000000)
        user.ShowWindow(self.hwnd, 0)
        self.root.attributes("-alpha", 1)

    def _visibility(self):
        visible = self.state != "ready"
        if visible != self.visible:
            # SW_SHOWNOACTIVATE prevents the floating bar taking keyboard focus.
            ctypes.windll.user32.ShowWindow(self.hwnd, 4 if visible else 0)
            self.visible = visible

    def _press(self, event):
        self.drag = event.x, event.y
        self.moved = False

    def _move(self, event):
        x, y = self.drag
        if abs(event.x-x) + abs(event.y-y) > 4:
            self.moved = True
        if self.moved:
            self.root.geometry(f"+{event.x_root-x}+{event.y_root-y}")

    def _release(self, event):
        if self.moved:
            return
        if event.x >= 278 * self.scale:
            if self.state == "recording":
                self.dispatch("cancel")
            else:
                self.open_panel()
        elif event.x < 52 * self.scale and self.state != "processing":
            self.dispatch("toggle")

    def _hover(self, event):
        self.bar.configure(cursor="hand2" if event.x < 52 * self.scale or event.x >= 278 * self.scale else "fleur")

    def set_state(self, state, detail=""):
        self.updates.put(("state", (state, detail)))

    def set_level(self, level):
        self.updates.put(("level", level))

    def show_result(self, text):
        self.updates.put(("result", text))

    def font(self, face, size, *styles):
        return (face, round(size * self.scale), *styles)

    def _draw(self):
        c = self.bar
        c.delete("all")
        c.create_line(27, 26, 297, 26, width=50, capstyle="round", fill=DARK)
        rec, busy = self.state == "recording", self.state == "processing"
        accent = "#ff907e" if rec or self.state == "error" else MINT
        elapsed = int(time.monotonic() - self.since)
        c.create_oval(9, 9, 43, 43, fill=accent, outline="")
        if rec:
            c.create_rectangle(20, 20, 32, 32, fill=DARK, outline="")
        else:
            c.create_text(26, 26, text="\ue720" if not busy else "\ue895",
                          fill=DARK, font=self.font("Segoe MDL2 Assets", -18))
        label = MESSAGES.get(self.detail, self.detail)
        if self.state == "ready":
            label = "口述栈"
            shortcut = self.config.hotkey_toggle or self.config.hotkey_start
            c.create_text(261, 26, text=key_label(shortcut)[:16], fill=MINT,
                          font=self.font(FONT, -13, "bold"), anchor="e")
            for i, h in enumerate((3, 6, 10, 5, 8, 4, 2)):
                c.create_line(139+i*6, 26-h, 139+i*6, 26+h, fill="#628780", width=3, capstyle="round")
        elif rec or busy:
            c.create_text(266, 26, text=f"{elapsed//60:02}:{elapsed%60:02}", fill="#dfece9",
                          font=self.font("Consolas", -14), anchor="e")
            if rec:
                for i, v in enumerate(self.levels):
                    h = 1 + 14 * v
                    c.create_line(126+i*3.5, 26-h, 126+i*3.5, 26+h, fill=MINT, width=2, capstyle="round")
            else:
                pos = 155 + math.sin(time.monotonic()*4) * 29
                c.create_line(126, 26, 211, 26, fill="#445452", width=4, capstyle="round")
                c.create_line(pos, 26, pos+26, 26, fill=accent, width=4, capstyle="round")
        c.create_text(56, 26, text=label, fill="#f5faf9", font=self.font(FONT, -14, "bold"), anchor="w")
        c.create_line(277, 16, 277, 36, fill="#3c494b")
        c.create_text(297, 26, text="\ue711" if rec else "\ue713", fill="#d7e3e3",
                      font=self.font("Segoe MDL2 Assets", -16))

        c.scale("all", 0, 0, self.scale, self.scale)
        for item in c.find_all():
            if c.type(item) == "line":
                c.itemconfigure(item, width=float(c.itemcget(item, "width")) * self.scale)

    def run_until(self, stopped):
        tray = tray_icon(lambda page: self.updates.put(("panel", page)), stopped.set)
        ready = threading.Event()

        def setup(icon):
            icon.visible = True
            ready.set()

        tray.run_detached(setup)

        def tick():
            if stopped.is_set():
                self.close_panel()
                self.root.destroy()
                return
            dirty = self.state in ("recording", "processing")
            while not self.updates.empty():
                kind, value = self.updates.get()
                if kind == "state":
                    if value[0] != self.state:
                        self.since = time.monotonic()
                    self.state, self.detail = value
                    if self.state == "recording":
                        self.stop_meter()
                        self.levels = [0.0] * 25
                        self.voice = VoiceMeter()
                elif kind == "level":
                    self.levels = self.levels[1:] + [self.voice.sample(value)]
                elif kind == "panel":
                    self.open_panel(value)
                else:
                    self.open_panel("结果", value)
                dirty = True
            if self.state in ("done", "error") and time.monotonic() - self.since > (3 if self.state == "error" else 0.9):
                self.state, dirty = "ready", True
            if dirty:
                if self.state != "ready":
                    self._draw()
                self._visibility()
            self.root.after(33 if dirty else 55, tick)

        try:
            tick()
            self.root.mainloop()
        finally:
            ready.wait(2)
            tray.stop()
        if not ready.is_set():
            raise RuntimeError("Tray initialization failed")

    def close_panel(self):
        self.stop_meter()
        if self.panel is not None:
            self.panel.destroy()
            self.panel = None

    def open_panel(self, page="输入", result=""):
        if self.panel is None:
            win = self.panel = tk.Toplevel(self.root, bg=PAPER)
            win.title("口述栈   /   KouScribe")
            win.geometry(f"{round(674*self.scale)}x{round(464*self.scale)}")
            win.resizable(False, False)
            win.protocol("WM_DELETE_WINDOW", self.close_panel)
            win.bind("<Escape>", lambda _: self.close_panel() if self.state != "recording" else None)
            side = tk.Frame(win, bg=DARK, width=round(158*self.scale))
            side.pack(side="left", fill="y")
            side.pack_propagate(False)
            tk.Label(side, text="口述栈", fg="white", bg=DARK, font=self.font(FONT, -22, "bold")).pack(anchor="w", padx=21, pady=(25, 0))
            tk.Label(side, text="KouScribe", fg=MINT, bg=DARK, font=self.font("Segoe UI", -14)).pack(anchor="w", padx=22, pady=(0, 28))
            self.nav = {}
            for name in ("输入", "术语表", "历史记录", "快捷键"):
                btn = self._button(side, name, lambda p=name: self._page(p), primary=False)
                btn.configure(anchor="w", padx=16, pady=9, fg="white", activebackground="#344843", activeforeground=MINT)
                btn.pack(padx=9, pady=2, fill="x")
                self.nav[name] = btn
            exit_btn = self._button(side, "退出程序", lambda: self.dispatch("exit"), False)
            exit_btn.configure(bg=DARK, fg="#b3c8c5")
            exit_btn.pack(side="bottom", fill="x", padx=10, pady=14)
            self.body = tk.Frame(win, bg=PAPER, padx=round(24*self.scale), pady=round(20*self.scale))
            self.body.pack(side="left", fill="both", expand=True)
        self._page(page, result)
        self.panel.deiconify()
        self.panel.lift()
        self.panel.focus_set()

    def _button(self, parent, title, command, primary=True):
        return tk.Button(parent, text=title, command=command, font=self.font(FONT, -14), bd=0, relief="flat",
                         cursor="hand2", padx=14, pady=6, bg=GREEN if primary else "#e6f3ee",
                         fg=PAPER if primary else GREEN, activebackground="#caf2e3")

    def _label(self, text, size=14, color=INK, bold=False, **pack):
        label = tk.Label(self.body, text=text, bg=PAPER, fg=color, anchor="w", justify="left",
                         font=self.font(FONT, -size, "bold" if bold else "normal"))
        label.pack(anchor="w", **pack)
        return label

    def _page(self, page, result=""):
        self.stop_meter()
        for item in self.body.winfo_children():
            item.destroy()
        for name, button in self.nav.items():
            button.configure(bg="#314743" if page == name else DARK, fg=MINT if page == name else "#e3efed")
        self._label(page, 22, bold=True, pady=(0, 15))
        self.footer = tk.Frame(self.body, bg=PAPER)
        self.footer.pack(side="bottom", fill="x")
        self.notice = tk.Label(self.footer, text="", fg=GREEN, bg=PAPER, font=self.font(FONT, -13))
        self.notice.pack(side="left")
        if page == "输入":
            self._settings()
        elif page == "快捷键":
            for title, key in (("听写 / 完成", self.config.hotkey_toggle), ("开始", self.config.hotkey_start),
                               ("停止", self.config.hotkey_stop), ("提问 / 编辑选区", self.config.hotkey_edit_selection),
                               ("语音翻译", self.config.hotkey_translate), ("放弃录音", "Esc"), ("退出", self.config.hotkey_exit)):
                if key:
                    row = tk.Frame(self.body, bg="#eff6f4", padx=12, pady=8)
                    row.pack(fill="x", pady=3)
                    for text, color, side in ((title, INK, "left"), (key_label(key), GREEN, "right")):
                        tk.Label(row, text=text, bg="#eff6f4", fg=color, font=self.font(FONT, -14)).pack(side=side)
        elif page == "术语表":
            self._label("错词 = 标准写法     /     例如：派森=Python", color=MUTED, pady=(0, 10))
            editor = self._editor(self.glossary())

            def save():
                try:
                    if not self.config.refine_glossary_file:
                        self.config = self.preferences(refine_glossary_file="glossary.txt")
                    self.save_glossary(editor.get("1.0", "end-1c"))
                    self.notice.configure(text="已更新术语")
                except OSError:
                    self.notice.configure(text="写入失败，请检查权限")

            self._button(self.footer, "保存术语", save).pack(side="right")
        elif page == "历史记录":
            self._history()
        else:
            self._editor(result, readonly=True)
            self._button(self.footer, "复制结果", lambda: self._copy(result)).pack(side="right")

    def _editor(self, value, readonly=False):
        editor = tk.Text(self.body, bg="#f2f6f5", fg=INK, wrap="word", font=self.font(FONT, -14), padx=12, pady=12,
                         bd=0, spacing2=4, undo=True, width=35, height=5)
        editor.insert("1.0", value)
        if readonly:
            editor.configure(state="disabled")
        editor.pack(fill="both", expand=True, pady=(0, 12))
        return editor

    def _copy(self, text):
        try:
            pyperclip.copy(text)
            self.notice.configure(text="已复制")
        except pyperclip.PyperclipException:
            self.notice.configure(text="剪贴板不可用")

    def _history(self):
        entries = self.history()[::-1]
        if not entries:
            self._label("暂无本地记录", color=MUTED)
            return
        items = tk.Listbox(self.body, height=5, bd=0, font=self.font(FONT, -14), selectbackground="#c8f5e3",
                           selectforeground=GREEN, activestyle="none", exportselection=False)
        items.pack(fill="x", pady=(0, 10))
        for item in entries:
            summary = (item.get("refined") or item.get("raw", "")).replace("\n", " ")
            items.insert("end", f"{item.get('timestamp','')[5:16].replace('T',' ')}    {summary[:23]}")
        items.selection_set(0)
        editor = self._editor("", readonly=True)

        def selected():
            return entries[items.curselection()[0]]

        def display(_=None):
            entry = selected()
            timing = entry.get("timings", {})
            self.notice.configure(text=f"识别 {timing.get('asr',0):.1f}s   整理 {timing.get('refine',0):.1f}s")
            editor.configure(state="normal")
            editor.delete("1.0", "end")
            editor.insert("end", entry.get("refined") or "整理失败")
            editor.insert("end", "\n\n原始识别\n" + entry.get("raw", ""))
            editor.configure(state="disabled")

        items.bind("<<ListboxSelect>>", display)
        display()
        self._button(self.footer, "复制", lambda: self._copy(selected().get("refined") or selected()["raw"])).pack(side="right")
        self._button(self.footer, "重新整理", lambda: self.dispatch("retry", selected()), False).pack(side="right", padx=8)

    def _settings(self):
        cfg = self.config
        self._label("麦克风", bold=True)
        row = tk.Frame(self.body, bg=PAPER)
        row.pack(fill="x", pady=6)
        devices = {"系统默认设备": None}
        try:
            for i, device in enumerate(sd.query_devices()):
                if device["max_input_channels"] > 0:
                    devices[f'{i}   {device["name"]}'] = i
        except sd.PortAudioError:
            self.notice.configure(text="找不到输入设备")
        mic = ttk.Combobox(row, values=list(devices), state="readonly", font=self.font(FONT, -13))
        mic.set(next((name for name, i in devices.items() if i == cfg.input_device), "系统默认设备"))
        mic.pack(side="left", expand=True, fill="x", ipady=3)
        self.test = self._button(row, "试音", lambda: self._meter(devices[mic.get()]), False)
        self.test.pack(side="left", padx=(10, 0))
        self.meter = tk.Canvas(self.body, height=6, bg="#e0ebe8", highlightthickness=0)
        self.meter.pack(fill="x", pady=(2, 16))
        grid = tk.Frame(self.body, bg=PAPER)
        grid.pack(fill="x")
        mode = tk.StringVar(value=MODES.get(cfg.refine_mode, cfg.refine_mode))
        language = tk.StringVar(value=cfg.translate_target)
        days = tk.StringVar(value=str(cfg.history_days))
        for col, (name, var, options) in enumerate((
            ("输出风格", mode, list(MODES.values())),
            ("翻译目标", language, ["英语", "简体中文", "日语", "韩语", "法语", "德语", "西班牙语"]),
            ("历史天数 · 0 不限", days, ["0", "7", "30", "90"]),
        )):
            tk.Label(grid, text=name, bg=PAPER, fg=INK, font=self.font(FONT, -13)).grid(row=0, column=col, sticky="w")
            field = ttk.Combobox(grid, textvariable=var, state="readonly", values=options, width=12, font=self.font(FONT, -13))
            field.grid(row=1, column=col, sticky="w", pady=(6, 0), padx=(0, 13), ipady=3)
        history = tk.BooleanVar(value=cfg.save_history)
        audio = tk.BooleanVar(value=cfg.save_audio)
        privacy = tk.Frame(self.body, bg=PAPER)
        privacy.pack(fill="x", pady=18)
        for title, var in (("保存本地历史", history), ("保存录音与诊断", audio)):
            tk.Checkbutton(privacy, text=title, variable=var, bg=PAPER, fg=INK, font=self.font(FONT, -14)).pack(side="left", padx=(0, 16))
        self._label(f"语音识别     {cfg.asr_model}", color=MUTED, size=13)
        self._label("文字整理     " + (cfg.llm_model if cfg.llm_api_key else "本地术语替换"), color=MUTED, size=13)

        def save():
            self.stop_meter()
            try:
                style = next((k for k, v in MODES.items() if v == mode.get()), cfg.refine_mode)
                self.config = self.preferences(input_device=devices[mic.get()], translate_target=language.get(),
                                               refine_mode=style, save_history=history.get(), save_audio=audio.get(),
                                               history_days=int(days.get()))
                self.notice.configure(text="已保存，下次录音生效")
            except (ValueError, OSError):
                self.notice.configure(text="无法保存设置")

        self._button(self.footer, "保存设置", save).pack(side="right")

    def _meter(self, device):
        if self.mic is not None:
            self.stop_meter()
            return
        if self.state in ("recording", "processing"):
            self.notice.configure(text="请先结束当前任务")
            return

        def callback(indata, frames, timing, status):
            self.peak = min(1.0, float(abs(indata).max()) * 7)

        def draw():
            if self.mic is not None:
                self.meter.delete("all")
                self.meter.create_rectangle(0, 0, self.peak*self.meter.winfo_width(), 6, fill=GREEN, width=0)
                self.meter.after(50, draw)

        try:
            self.mic = sd.InputStream(device=device, samplerate=16000, channels=1, callback=callback)
            self.mic.start()
            self.test.configure(text="停止")
            self.notice.configure(text="本地试音中")
            draw()
        except (ValueError, sd.PortAudioError):
            self.stop_meter()
            self.notice.configure(text="无法打开麦克风")

    def stop_meter(self):
        if self.mic is not None:
            self.mic.close()
            self.mic = None
            self.test.configure(text="试音")
            self.meter.delete("all")
            self.notice.configure(text="")
