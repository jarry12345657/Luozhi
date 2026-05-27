from __future__ import annotations

import argparse
import shutil
import logging
import os
import queue
import sys
import tempfile
import threading
import time
import wave
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import keyboard
import numpy as np
import pyautogui
import pyperclip
import sounddevice as sd
from dotenv import load_dotenv
from openai import OpenAI
from openai import DefaultHttpxClient


SAMPLE_RATE = 16000
CHANNELS = 1
_WHISPER_MODELS = {}
_LOGGING_READY = False


def env_flag(name: str, default: str = "1") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def setup_logging() -> Path:
    global _LOGGING_READY
    log_path = app_base_dir() / "typeless-lite.log"
    if not _LOGGING_READY:
        logging.basicConfig(
            filename=log_path,
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            encoding="utf-8",
        )
        _LOGGING_READY = True
    logging.info("typeless-lite starting from %s", app_base_dir())
    return log_path


def show_fatal_error(exc: BaseException, log_path: Path) -> None:
    try:
        import tkinter.messagebox as messagebox

        messagebox.showerror(
            "typeless-lite failed to start",
            f"{type(exc).__name__}: {exc}\n\nLog file:\n{log_path}",
        )
    except Exception:
        print(f"Fatal error: {type(exc).__name__}: {exc}")
        print(f"Log file: {log_path}")


def hotkey_hint(config: "Config") -> str:
    parts = []
    if config.hotkey_toggle:
        parts.append(f"{config.hotkey_toggle} start/stop")
    else:
        if config.hotkey_start:
            parts.append(f"{config.hotkey_start} start")
        if config.hotkey_stop:
            parts.append(f"{config.hotkey_stop} stop")
    if config.hotkey_exit:
        parts.append(f"{config.hotkey_exit} exit")
    return " · ".join(parts)


@dataclass(frozen=True)
class Config:
    hotkey_start: str
    hotkey_stop: str
    hotkey_toggle: str
    hotkey_exit: str
    asr_provider: str
    asr_model: str
    asr_language: str
    asr_device: str
    asr_compute_type: str
    asr_beam_size: int
    min_audio_rms: float
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_timeout_seconds: float
    llm_max_retries: int
    refine_fallback_to_raw: bool
    paste_after_refine: bool
    copy_after_refine: bool
    show_overlay: bool
    preload_asr: bool
    save_audio: bool
    save_audio_dir: str

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            hotkey_start=os.getenv("HOTKEY_START", "right ctrl"),
            hotkey_stop=os.getenv("HOTKEY_STOP", ""),
            hotkey_toggle=os.getenv("HOTKEY_TOGGLE", "f8"),
            hotkey_exit=os.getenv("HOTKEY_EXIT", "f9"),
            asr_provider=os.getenv("ASR_PROVIDER", "local").lower(),
            asr_model=os.getenv("ASR_MODEL", "base"),
            asr_language=os.getenv("ASR_LANGUAGE", "zh"),
            asr_device=os.getenv("ASR_DEVICE", "cpu"),
            asr_compute_type=os.getenv("ASR_COMPUTE_TYPE", "int8"),
            asr_beam_size=int(os.getenv("ASR_BEAM_SIZE", "1")),
            min_audio_rms=float(os.getenv("MIN_AUDIO_RMS", "0.003")),
            llm_base_url=os.getenv("LLM_BASE_URL", ""),
            llm_api_key=os.getenv("LLM_API_KEY", ""),
            llm_model=os.getenv("LLM_MODEL", "gpt-4.1-mini"),
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "12")),
            llm_max_retries=int(os.getenv("LLM_MAX_RETRIES", "0")),
            refine_fallback_to_raw=env_flag("REFINE_FALLBACK_TO_RAW"),
            paste_after_refine=env_flag("PASTE_AFTER_REFINE"),
            copy_after_refine=env_flag("COPY_AFTER_REFINE"),
            show_overlay=env_flag("SHOW_OVERLAY"),
            preload_asr=env_flag("PRELOAD_ASR", "0"),
            save_audio=env_flag("SAVE_AUDIO", "0"),
            save_audio_dir=os.getenv("SAVE_AUDIO_DIR", "recordings"),
        )


class NullStatus:
    def set_state(self, state: str, detail: str = "") -> None:
        return

    def set_level(self, level: float) -> None:
        return

    def run_until(self, stopped: threading.Event) -> None:
        while not stopped.is_set():
            time.sleep(0.2)


class StatusOverlay:
    def __init__(self, config: Config) -> None:
        import tkinter as tk
        from tkinter import ttk

        self._tk = tk
        self._events: queue.Queue[tuple] = queue.Queue()
        self._state = "ready"
        self._detail = hotkey_hint(config)
        self._level = 0.0
        self._recording_started_at: float | None = None
        self._drag_offset = (0, 0)

        self.root = tk.Tk()
        self.root.title("typeless-lite")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.94)
        self.root.configure(bg="#111827")

        self.frame = tk.Frame(self.root, bg="#111827", padx=14, pady=10)
        self.frame.pack(fill="both", expand=True)

        self.title = tk.Label(
            self.frame,
            text="Ready",
            fg="#f9fafb",
            bg="#111827",
            font=("Microsoft YaHei UI", 10, "bold"),
            anchor="w",
        )
        self.title.pack(fill="x")

        self.detail = tk.Label(
            self.frame,
            text=self._detail,
            fg="#9ca3af",
            bg="#111827",
            font=("Microsoft YaHei UI", 8),
            anchor="w",
        )
        self.detail.pack(fill="x", pady=(2, 8))

        self.canvas = tk.Canvas(
            self.frame,
            width=260,
            height=28,
            highlightthickness=0,
            bg="#111827",
        )
        self.canvas.pack(fill="x")

        self.progress = ttk.Progressbar(
            self.frame,
            mode="indeterminate",
            length=260,
        )
        self.progress.pack(fill="x", pady=(8, 0))
        self.progress.stop()

        for widget in (self.root, self.frame, self.title, self.detail, self.canvas):
            widget.bind("<ButtonPress-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._drag)

        self._place_bottom_center()
        self._redraw_meter()
        self.root.after(80, self._poll)

    def set_state(self, state: str, detail: str = "") -> None:
        self._events.put(("state", state, detail))

    def set_level(self, level: float) -> None:
        self._events.put(("level", max(0.0, min(1.0, level))))

    def run_until(self, stopped: threading.Event) -> None:
        def watch_stop() -> None:
            if stopped.is_set():
                self.root.quit()
                return
            self.root.after(150, watch_stop)

        self.root.after(150, watch_stop)
        self.root.mainloop()
        self.root.destroy()

    def _place_bottom_center(self) -> None:
        self.root.update_idletasks()
        width = 290
        height = 104
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(12, (screen_w - width) // 2)
        y = max(12, screen_h - height - 86)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _start_drag(self, event) -> None:
        self._drag_offset = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _drag(self, event) -> None:
        x = event.x_root - self._drag_offset[0]
        y = event.y_root - self._drag_offset[1]
        self.root.geometry(f"+{x}+{y}")

    def _poll(self) -> None:
        while True:
            try:
                event = self._events.get_nowait()
            except queue.Empty:
                break
            if event[0] == "state":
                self._state, self._detail = event[1], event[2]
                if self._state == "recording":
                    self._recording_started_at = time.time()
                    self.progress.stop()
                elif self._state == "processing":
                    self._recording_started_at = None
                    self.progress.start(12)
                else:
                    self._recording_started_at = None
                    self.progress.stop()
                    self._level = 0.0
                self._render_text()
                self._redraw_meter()
            elif event[0] == "level":
                self._level = event[1]
                self._redraw_meter()

        if self._state == "recording":
            self._render_text()
        self.root.after(80, self._poll)

    def _render_text(self) -> None:
        titles = {
            "ready": "Ready",
            "recording": "Listening",
            "processing": "Processing",
            "done": "Done",
            "error": "Error",
        }
        detail = self._detail
        if self._state == "recording" and self._recording_started_at:
            elapsed = int(time.time() - self._recording_started_at)
            detail = f"{detail}  {elapsed:02d}s"
        self.title.config(text=titles.get(self._state, self._state.title()))
        self.detail.config(text=detail)

    def _redraw_meter(self) -> None:
        self.canvas.delete("all")
        bars = 22
        width = 260
        height = 28
        gap = 3
        bar_w = (width - gap * (bars - 1)) / bars
        active = int(round(self._level * bars))
        color = "#22c55e" if self._state == "recording" else "#3b82f6"
        for index in range(bars):
            x0 = index * (bar_w + gap)
            x1 = x0 + bar_w
            scale = 0.25 + 0.75 * ((index % 5) + 1) / 5
            bar_h = height * scale
            y0 = (height - bar_h) / 2
            fill = color if index < active else "#374151"
            self.canvas.create_rectangle(x0, y0, x1, y0 + bar_h, fill=fill, width=0)


class Recorder:
    def __init__(self, status: NullStatus | StatusOverlay | None = None) -> None:
        self._frames: list[np.ndarray] = []
        self._recording = threading.Event()
        self._stream = None
        self._status = status or NullStatus()
        self._last_level_at = 0.0

    @property
    def is_recording(self) -> bool:
        return self._recording.is_set()

    def start(self) -> None:
        if self.is_recording:
            return
        self._frames.clear()
        self._recording.set()

        def callback(indata, frames, time_info, status) -> None:
            if status:
                print(f"[audio] {status}")
            if self._recording.is_set():
                self._frames.append(indata.copy())
                now = time.time()
                if now - self._last_level_at >= 0.05:
                    rms = float(np.sqrt(np.mean(indata * indata)))
                    self._status.set_level(min(1.0, rms * 35))
                    self._last_level_at = now

        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            callback=callback,
        )
        self._stream.start()
        self._status.set_state("recording", "Speak now")
        print("Recording... press hotkey again to stop.")

    def stop(self) -> Path | None:
        if not self.is_recording:
            return None
        self._recording.clear()
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        if not self._frames:
            print("No audio captured.")
            self._status.set_state("ready", "No audio captured")
            return None
        audio = np.concatenate(self._frames, axis=0)
        return write_wav(audio)


def write_wav(audio: np.ndarray) -> Path:
    audio = np.clip(audio, -1.0, 1.0)
    pcm = (audio * 32767).astype(np.int16)
    fd, name = tempfile.mkstemp(prefix="typeless_", suffix=".wav")
    os.close(fd)
    path = Path(name)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return path


def transcribe(path: Path, config: Config) -> str:
    if is_quiet_wav(path, config.min_audio_rms):
        return ""
    if config.asr_provider == "openai":
        client = make_openai_client(config)
        with path.open("rb") as audio_file:
            result = client.audio.transcriptions.create(
                model=config.asr_model,
                file=audio_file,
                language=config.asr_language,
            )
        return result.text.strip()

    model = get_local_whisper_model(config)
    segments, _ = model.transcribe(
        str(path),
        language=config.asr_language,
        beam_size=config.asr_beam_size,
    )
    return "".join(segment.text for segment in segments).strip()


def is_quiet_wav(path: Path, min_rms: float) -> bool:
    return wav_rms(path) < min_rms


def wav_rms(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        data = wf.readframes(wf.getnframes())
    if not data:
        return 0.0
    samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32767.0
    return float(np.sqrt(np.mean(samples * samples)))


def save_audio_diagnostic(
    source: Path,
    config: Config,
    rms: float,
    raw: str = "",
    refined: str = "",
    timings: dict[str, float] | None = None,
) -> Path | None:
    if not config.save_audio:
        return None
    output_dir = Path(config.save_audio_dir)
    if not output_dir.is_absolute():
        output_dir = app_base_dir() / output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    audio_path = output_dir / f"{timestamp}_{source.stem}.wav"
    shutil.copy2(source, audio_path)
    lines = [
        f"audio={audio_path.name}",
        f"rms={rms:.6f}",
        f"asr_provider={config.asr_provider}",
        f"asr_model={config.asr_model}",
        f"asr_language={config.asr_language}",
        f"asr_device={config.asr_device}",
        f"asr_compute_type={config.asr_compute_type}",
        f"asr_beam_size={config.asr_beam_size}",
        "",
        "[raw_asr]",
        raw,
    ]
    if refined:
        lines.extend(["", "[refined]", refined])
    if timings:
        lines.extend(["", "[timing]"])
        lines.extend(f"{key}={value:.3f}s" for key, value in timings.items())
    audio_path.with_suffix(".txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"Saved audio diagnostic: {audio_path}")
    return audio_path


def get_local_whisper_model(config: Config):
    key = (config.asr_model, config.asr_device, config.asr_compute_type)
    if key not in _WHISPER_MODELS:
        from faster_whisper import WhisperModel

        model_ref = resolve_local_asr_model(config.asr_model)
        print(
            "Loading local ASR model: "
            f"{config.asr_model} ({config.asr_device}/{config.asr_compute_type})",
            flush=True,
        )
        _WHISPER_MODELS[key] = WhisperModel(
            model_ref,
            device=config.asr_device,
            compute_type=config.asr_compute_type,
        )
    return _WHISPER_MODELS[key]


def resolve_local_asr_model(model_name: str) -> str:
    configured = os.getenv("ASR_MODEL_PATH", "").strip()
    if configured:
        return configured
    bundled = resource_path("models") / f"faster-whisper-{model_name}"
    if bundled.exists():
        return str(bundled)
    local = app_base_dir() / "models" / f"faster-whisper-{model_name}"
    if local.exists():
        return str(local)
    return model_name


def refine_text(raw_text: str, config: Config) -> str:
    if not raw_text:
        return ""
    if not config.llm_api_key:
        return raw_text

    client = make_openai_client(config)
    system_prompt = (
        "你是语音输入纠错器。只输出可直接粘贴的最终文本，不解释，不用 Markdown 代码块。"
        "修正错字、同音词、口音误识别、标点和中英文空格。"
        "自然语言按语义分段；代码按结构换行缩进。"
        "口述代码时直接输出代码；定义函数/参数/返回/打印/循环/判断/导入要转成代码结构。"
        "保留变量名、函数名、命令和技术词；疑似英文函数名要结合上下文修正。"
        "换行=真实换行；空行=两个换行；缩进=四个空格。"
    )
    user_prompt = f"原始转写：\n{raw_text}"
    response = client.chat.completions.create(
        model=config.llm_model,
        temperature=0,
        timeout=config.llm_timeout_seconds,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content.strip()


def make_openai_client(config: Config) -> OpenAI:
    kwargs = {"api_key": config.llm_api_key}
    if config.llm_base_url:
        kwargs["base_url"] = config.llm_base_url
    kwargs["http_client"] = DefaultHttpxClient(
        trust_env=False,
        timeout=config.llm_timeout_seconds,
    )
    kwargs["max_retries"] = config.llm_max_retries
    return OpenAI(**kwargs)


def emit_text(text: str, config: Config) -> None:
    if not text:
        print("No text generated.")
        return
    print("\n--- result ---")
    print(text)
    print("--------------\n")
    if config.copy_after_refine:
        pyperclip.copy(text)
    if config.paste_after_refine:
        time.sleep(0.15)
        pyautogui.hotkey("ctrl", "v")


def process_audio(path: Path, config: Config, status: NullStatus | StatusOverlay | None = None) -> None:
    status = status or NullStatus()
    total_start = time.perf_counter()
    rms = wav_rms(path)
    raw = ""
    refined = ""
    timings: dict[str, float] = {}
    try:
        status.set_state("processing", "Transcribing audio")
        asr_start = time.perf_counter()
        raw = transcribe(path, config)
        asr_seconds = time.perf_counter() - asr_start
        timings["asr"] = asr_seconds
        print(f"Audio RMS: {rms:.6f}")
        print(f"Raw: {raw}")
        if not raw:
            print(f"Timing: asr={asr_seconds:.2f}s total={time.perf_counter() - total_start:.2f}s")
            timings["total"] = time.perf_counter() - total_start
            save_audio_diagnostic(path, config, rms, raw=raw, timings=timings)
            status.set_state("ready", "No speech detected")
            return
        status.set_state("processing", "Correcting and formatting")
        refine_start = time.perf_counter()
        try:
            refined = refine_text(raw, config)
        except Exception as exc:
            if not config.refine_fallback_to_raw:
                raise
            print(f"Refine failed, falling back to raw ASR: {exc}")
            refined = raw
        refine_seconds = time.perf_counter() - refine_start
        timings["refine"] = refine_seconds
        status.set_state("processing", "Pasting result")
        paste_start = time.perf_counter()
        emit_text(refined, config)
        paste_seconds = time.perf_counter() - paste_start
        total_seconds = time.perf_counter() - total_start
        timings["paste"] = paste_seconds
        timings["total"] = total_seconds
        save_audio_diagnostic(path, config, rms, raw=raw, refined=refined, timings=timings)
        print(
            "Timing: "
            f"asr={asr_seconds:.2f}s "
            f"refine={refine_seconds:.2f}s "
            f"paste={paste_seconds:.2f}s "
            f"total={total_seconds:.2f}s"
        )
        status.set_state("done", "Pasted to cursor")
    except Exception as exc:
        status.set_state("error", str(exc)[:64])
        print(f"Failed: {exc}")
    finally:
        path.unlink(missing_ok=True)


def record_once(seconds: float, config: Config) -> None:
    recorder = Recorder()
    recorder.start()
    time.sleep(seconds)
    path = recorder.stop()
    if path:
        process_audio(path, config)


def run_hotkey_loop(config: Config) -> None:
    status = StatusOverlay(config) if config.show_overlay else NullStatus()
    recorder = Recorder(status)
    work_queue: queue.Queue[Path] = queue.Queue()
    stopped = threading.Event()
    status.set_state("ready", hotkey_hint(config))
    if config.preload_asr and config.asr_provider == "local":
        threading.Thread(target=preload_asr_model, args=(config, status), daemon=True).start()

    def worker() -> None:
        while not stopped.is_set():
            try:
                path = work_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            process_audio(path, config, status)

    def start_recording() -> None:
        if not recorder.is_recording:
            recorder.start()

    def stop_recording() -> None:
        path = recorder.stop()
        if path:
            status.set_state("processing", "Queued")
            work_queue.put(path)

    def toggle_recording() -> None:
        if recorder.is_recording:
            stop_recording()
        else:
            start_recording()

    threading.Thread(target=worker, daemon=True).start()
    registered: set[str] = set()
    if config.hotkey_toggle:
        keyboard.add_hotkey(config.hotkey_toggle, toggle_recording)
        registered.add(config.hotkey_toggle)
    if config.hotkey_start and config.hotkey_start not in registered:
        keyboard.add_hotkey(config.hotkey_start, start_recording)
        registered.add(config.hotkey_start)
    if config.hotkey_stop and config.hotkey_stop not in registered:
        keyboard.add_hotkey(config.hotkey_stop, stop_recording)
        registered.add(config.hotkey_stop)
    keyboard.add_hotkey(config.hotkey_exit, stopped.set)
    print(
        "Ready. "
        f"Start: {config.hotkey_start}; stop: {config.hotkey_stop}; "
        f"toggle: {config.hotkey_toggle or 'disabled'}; exit: {config.hotkey_exit}"
    )
    status.run_until(stopped)


def preload_asr_model(config: Config, status: NullStatus | StatusOverlay) -> None:
    try:
        status.set_state("processing", f"Loading ASR {config.asr_model}")
        start = time.perf_counter()
        get_local_whisper_model(config)
        print(f"Timing: preload_asr={time.perf_counter() - start:.2f}s")
        status.set_state("ready", hotkey_hint(config))
    except Exception as exc:
        print(f"Failed to preload ASR: {exc}")
        status.set_state("error", f"ASR preload failed: {str(exc)[:42]}")


def app_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_path(relative_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", app_base_dir()))
    return base / relative_path


def main() -> None:
    log_path = setup_logging()
    load_dotenv(app_base_dir() / ".env")
    config = Config.from_env()
    logging.info(
        "config asr_provider=%s asr_model=%s asr_device=%s llm_model=%s overlay=%s preload_asr=%s",
        config.asr_provider,
        config.asr_model,
        config.asr_device,
        config.llm_model,
        config.show_overlay,
        config.preload_asr,
    )
    parser = argparse.ArgumentParser(description="Minimal typeless-style voice input.")
    parser.add_argument("--once", type=float, help="Record once for N seconds, then exit.")
    parser.add_argument("--self-test-asr", action="store_true", help="Load the local ASR model, then exit.")
    parser.add_argument("--self-test-imports", action="store_true", help="Step through native ASR imports, then exit.")
    parser.add_argument("--self-test-startup", action="store_true", help="Load config and basic UI dependencies, then exit.")
    args = parser.parse_args()
    if args.self_test_startup:
        if config.show_overlay:
            import tkinter  # noqa: F401
        print("startup self-test ok")
    elif args.self_test_asr:
        start = time.perf_counter()
        get_local_whisper_model(config)
        print(f"asr self-test ok: {time.perf_counter() - start:.2f}s")
    elif args.self_test_imports:
        print("import numpy...", flush=True)
        import numpy  # noqa: F401

        print("import ctranslate2...", flush=True)
        import ctranslate2

        print("ctranslate2 compute types...", flush=True)
        print(ctranslate2.get_supported_compute_types("cpu"), flush=True)

        print("import faster_whisper...", flush=True)
        import faster_whisper  # noqa: F401

        print("native imports self-test ok", flush=True)
    elif args.once:
        record_once(args.once, config)
    else:
        run_hotkey_loop(config)


if __name__ == "__main__":
    log_path = app_base_dir() / "typeless-lite.log"
    try:
        main()
    except Exception as exc:
        if not _LOGGING_READY:
            setup_logging()
        logging.exception("fatal startup error")
        show_fatal_error(exc, log_path)
        raise
