from __future__ import annotations

import argparse
import base64
import json
import shutil
import logging
import os
import queue
import re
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
APP_NAME = "KouScribe"
APP_NAME_CN = "口述栈"
APP_DISPLAY_NAME = f"{APP_NAME} ({APP_NAME_CN})"
APP_SLUG = "kouscribe"
_WHISPER_MODELS = {}
_FUNASR_MODELS = {}
_LOGGING_READY = False


def env_flag(name: str, default: str = "1") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def setup_logging() -> Path:
    global _LOGGING_READY
    log_path = app_base_dir() / f"{APP_SLUG}.log"
    if not _LOGGING_READY:
        logging.basicConfig(
            filename=log_path,
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            encoding="utf-8",
        )
        _LOGGING_READY = True
    logging.info("%s starting from %s", APP_NAME, app_base_dir())
    return log_path


def show_fatal_error(exc: BaseException, log_path: Path) -> None:
    try:
        import tkinter.messagebox as messagebox

        messagebox.showerror(
            f"{APP_NAME} failed to start",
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
    if config.hotkey_edit_selection:
        parts.append(f"{config.hotkey_edit_selection} edit selection")
    return " · ".join(parts)


@dataclass(frozen=True)
class Config:
    hotkey_start: str
    hotkey_stop: str
    hotkey_toggle: str
    hotkey_edit_selection: str
    hotkey_exit: str
    asr_provider: str
    asr_model: str
    asr_language: str
    asr_device: str
    asr_compute_type: str
    asr_beam_size: int
    asr_hotwords: str
    asr_initial_prompt: str
    asr_condition_on_previous_text: bool
    asr_vad_filter: bool
    asr_base_url: str
    asr_api_key: str
    asr_timeout_seconds: float
    asr_response_format: str
    asr_extra_body: str
    min_audio_rms: float
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_timeout_seconds: float
    llm_max_retries: int
    refine_mode: str
    refine_extra_instruction: str
    refine_glossary: str
    refine_glossary_file: str
    snippets: str
    snippets_file: str
    app_profile_rules: str
    save_history: bool
    history_file: str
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
            hotkey_edit_selection=os.getenv("HOTKEY_EDIT_SELECTION", "f7"),
            hotkey_exit=os.getenv("HOTKEY_EXIT", "f9"),
            asr_provider=os.getenv("ASR_PROVIDER", "local").lower(),
            asr_model=os.getenv("ASR_MODEL", "base"),
            asr_language=os.getenv("ASR_LANGUAGE", "zh"),
            asr_device=os.getenv("ASR_DEVICE", "cpu"),
            asr_compute_type=os.getenv("ASR_COMPUTE_TYPE", "int8"),
            asr_beam_size=int(os.getenv("ASR_BEAM_SIZE", "1")),
            asr_hotwords=os.getenv("ASR_HOTWORDS", "").strip(),
            asr_initial_prompt=os.getenv("ASR_INITIAL_PROMPT", "").strip(),
            asr_condition_on_previous_text=env_flag("ASR_CONDITION_ON_PREVIOUS_TEXT", "1"),
            asr_vad_filter=env_flag("ASR_VAD_FILTER", "0"),
            asr_base_url=os.getenv("ASR_BASE_URL", "").strip(),
            asr_api_key=os.getenv("ASR_API_KEY", "").strip(),
            asr_timeout_seconds=float(os.getenv("ASR_TIMEOUT_SECONDS", os.getenv("LLM_TIMEOUT_SECONDS", "30"))),
            asr_response_format=os.getenv("ASR_RESPONSE_FORMAT", "text").strip(),
            asr_extra_body=os.getenv("ASR_EXTRA_BODY", "").strip(),
            min_audio_rms=float(os.getenv("MIN_AUDIO_RMS", "0.003")),
            llm_base_url=os.getenv("LLM_BASE_URL", ""),
            llm_api_key=os.getenv("LLM_API_KEY", ""),
            llm_model=os.getenv("LLM_MODEL", "gpt-4.1-mini"),
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "12")),
            llm_max_retries=int(os.getenv("LLM_MAX_RETRIES", "0")),
            refine_mode=os.getenv("REFINE_MODE", "auto").strip().lower(),
            refine_extra_instruction=os.getenv("REFINE_EXTRA_INSTRUCTION", "").strip(),
            refine_glossary=os.getenv("REFINE_GLOSSARY", "").strip(),
            refine_glossary_file=os.getenv("REFINE_GLOSSARY_FILE", "").strip(),
            snippets=os.getenv("SNIPPETS", "").strip(),
            snippets_file=os.getenv("SNIPPETS_FILE", "").strip(),
            app_profile_rules=os.getenv("APP_PROFILE_RULES", "").strip(),
            save_history=env_flag("SAVE_HISTORY", "1"),
            history_file=os.getenv("HISTORY_FILE", "history.jsonl"),
            refine_fallback_to_raw=env_flag("REFINE_FALLBACK_TO_RAW"),
            paste_after_refine=env_flag("PASTE_AFTER_REFINE"),
            copy_after_refine=env_flag("COPY_AFTER_REFINE"),
            show_overlay=env_flag("SHOW_OVERLAY"),
            preload_asr=env_flag("PRELOAD_ASR", "0"),
            save_audio=env_flag("SAVE_AUDIO", "0"),
            save_audio_dir=os.getenv("SAVE_AUDIO_DIR", "recordings"),
        )


@dataclass(frozen=True)
class AudioJob:
    path: Path
    selected_text: str = ""
    mode_override: str = ""
    active_app_title: str = ""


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
        self.root.title(APP_DISPLAY_NAME)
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
    fd, name = tempfile.mkstemp(prefix=f"{APP_SLUG}_", suffix=".wav")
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
    if config.asr_provider in {"mimo", "xiaomi", "xiaomi_mimo"}:
        return transcribe_mimo(path, config)
    if config.asr_provider == "openai":
        client = make_asr_client(config)
        transcription_args = {
            "model": config.asr_model,
            "language": config.asr_language,
            "timeout": config.asr_timeout_seconds,
        }
        if config.asr_initial_prompt:
            transcription_args["prompt"] = config.asr_initial_prompt
        if config.asr_response_format:
            transcription_args["response_format"] = config.asr_response_format
        extra_body = build_asr_extra_body(config)
        if extra_body:
            transcription_args["extra_body"] = extra_body
        with path.open("rb") as audio_file:
            result = client.audio.transcriptions.create(file=audio_file, **transcription_args)
        return extract_transcription_text(result)
    if config.asr_provider == "funasr":
        return transcribe_funasr(path, config)

    model = get_local_whisper_model(config)
    segments, _ = model.transcribe(
        str(path),
        language=config.asr_language,
        beam_size=config.asr_beam_size,
        hotwords=config.asr_hotwords or None,
        initial_prompt=config.asr_initial_prompt or None,
        condition_on_previous_text=config.asr_condition_on_previous_text,
        vad_filter=config.asr_vad_filter,
    )
    return "".join(segment.text for segment in segments).strip()


def transcribe_mimo(path: Path, config: Config) -> str:
    client = make_asr_client(config)
    completion = client.chat.completions.create(
        model=config.asr_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_audio",
                        "input_audio": {"data": audio_data_url(path)},
                    }
                ],
            }
        ],
        extra_body=build_mimo_extra_body(config),
        timeout=config.asr_timeout_seconds,
    )
    return str(completion.choices[0].message.content or "").strip()


def audio_data_url(path: Path) -> str:
    mime_types = {".wav": "audio/wav", ".mp3": "audio/mpeg"}
    suffix = path.suffix.lower()
    if suffix not in mime_types:
        raise ValueError("MiMo ASR only supports .wav and .mp3 audio files")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_types[suffix]};base64,{encoded}"


def build_mimo_extra_body(config: Config) -> dict:
    body = {}
    if config.asr_extra_body:
        parsed = json.loads(config.asr_extra_body)
        if not isinstance(parsed, dict):
            raise ValueError("ASR_EXTRA_BODY must be a JSON object")
        body.update(parsed)
    options = body.setdefault("asr_options", {})
    if not isinstance(options, dict):
        raise ValueError("ASR_EXTRA_BODY.asr_options must be a JSON object")
    options.setdefault("language", config.asr_language or "auto")
    return body


def transcribe_funasr(path: Path, config: Config) -> str:
    model = get_funasr_model(config)
    options = {"batch_size_s": 60}
    if config.asr_hotwords:
        options["hotword"] = config.asr_hotwords
    result = model.generate(input=str(path), **options)
    if isinstance(result, list) and result:
        text = str(result[0].get("text", ""))
    else:
        text = str(result or "")
    return clean_funasr_text(text)


def extract_transcription_text(result) -> str:
    if isinstance(result, str):
        return result.strip()
    text = getattr(result, "text", "")
    if text:
        return str(text).strip()
    if isinstance(result, dict):
        return str(result.get("text", "")).strip()
    return str(result or "").strip()


def build_asr_extra_body(config: Config) -> dict:
    body = {}
    if config.asr_extra_body:
        parsed = json.loads(config.asr_extra_body)
        if not isinstance(parsed, dict):
            raise ValueError("ASR_EXTRA_BODY must be a JSON object")
        body.update(parsed)
    if config.asr_hotwords and "hotwords" not in body:
        body["hotwords"] = config.asr_hotwords
    return body


def clean_funasr_text(text: str) -> str:
    text = re.sub(r"<\|[^|]+\|>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    # Paraformer may return a space between every Chinese character.
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"(?<=[A-Za-z])\s+(?=[A-Za-z])", "", text)
    text = re.sub(r"\bn\s*c\b", "NC", text, flags=re.IGNORECASE)
    text = re.sub(r"\b3\s*d\b", "3D", text, flags=re.IGNORECASE)
    text = re.sub(r"\ba\s*i\b", "AI", text, flags=re.IGNORECASE)
    return text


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
        f"asr_hotwords={config.asr_hotwords}",
        f"asr_initial_prompt={config.asr_initial_prompt}",
        f"asr_condition_on_previous_text={config.asr_condition_on_previous_text}",
        f"asr_vad_filter={config.asr_vad_filter}",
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


def get_funasr_model(config: Config):
    key = config.asr_model
    if key not in _FUNASR_MODELS:
        from funasr import AutoModel

        print(f"Loading FunASR model: {config.asr_model}", flush=True)
        _FUNASR_MODELS[key] = AutoModel(model=config.asr_model, disable_update=True)
    return _FUNASR_MODELS[key]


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


MODE_INSTRUCTIONS = {
    "auto": "根据内容自动判断输出自然语言、代码、列表或短段落。",
    "plain": "输出清晰、简洁的普通中文文本。",
    "chat": "输出自然口语化文本，适合微信、聊天软件和即时回复。",
    "formal": "输出更正式、准确、克制的中文文本。",
    "email": "输出邮件或工作消息风格，必要时包含称呼、正文和礼貌结尾。",
    "notes": "输出结构化笔记，优先使用短段落和项目符号。",
    "code": "优先把口述编程内容转换成可直接粘贴的代码或技术说明。",
    "edit": "根据语音指令改写选中文本，只输出改写后的选中文本。",
    "translate_en": "把主要内容翻译成自然英文，保留必要的代码、变量和技术名词。",
}


def resolve_config_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return app_base_dir() / path


def read_config_text(value: str) -> str:
    if not value:
        return ""
    path = resolve_config_path(value)
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def split_config_entries(text: str) -> list[str]:
    entries: list[str] = []
    for line in text.replace("；", ";").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        entries.extend(part.strip() for part in line.split(";") if part.strip())
    return entries


def combined_glossary(config: Config) -> str:
    parts = [config.refine_glossary, read_config_text(config.refine_glossary_file)]
    return "\n".join(part for part in parts if part.strip())


def parse_key_value_entries(text: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for entry in split_config_entries(text):
        if "=" not in entry:
            continue
        key, value = entry.split("=", 1)
        key = key.strip()
        value = value.strip().replace("\\n", "\n")
        if key and value:
            pairs.append((key, value))
    return pairs


def apply_text_mappings(text: str, mappings: list[tuple[str, str]]) -> str:
    for wrong, right in mappings:
        text = text.replace(wrong, right)
    return text


def configured_snippets(config: Config) -> list[tuple[str, str]]:
    text = "\n".join(part for part in [config.snippets, read_config_text(config.snippets_file)] if part.strip())
    return parse_key_value_entries(text)


def normalize_trigger(text: str) -> str:
    return re.sub(r"[\s，。,.！？!?：:；;、]+", "", text).lower()


def find_snippet(raw_text: str, config: Config) -> str | None:
    normalized_raw = normalize_trigger(raw_text)
    for trigger, content in configured_snippets(config):
        normalized_trigger = normalize_trigger(trigger)
        if normalized_trigger and normalized_trigger in normalized_raw:
            return content
    return None


def get_active_window_title() -> str:
    try:
        return pyautogui.getActiveWindowTitle() or ""
    except Exception:
        return ""


def resolve_refine_mode(config: Config, active_app_title: str = "", mode_override: str = "") -> str:
    if mode_override:
        return mode_override.lower()
    configured = config.refine_mode or "auto"
    if configured != "auto":
        return configured
    title = active_app_title or get_active_window_title()
    title_lower = title.lower()
    for pattern, mode in parse_key_value_entries(config.app_profile_rules):
        if pattern.lower() in title_lower:
            return mode.lower()
    return configured


def build_system_prompt(config: Config, mode: str) -> str:
    mode_instruction = MODE_INSTRUCTIONS.get(mode, MODE_INSTRUCTIONS["auto"])
    system_prompt = (
        "你是语音输入纠错器。只输出可直接粘贴的最终文本，不解释，不用 Markdown 代码块。"
        "修正错字、同音词、口音误识别、标点和中英文空格。"
        "自然语言按语义分段；代码按结构换行缩进。"
        "口述代码时直接输出代码；定义函数/参数/返回/打印/循环/判断/导入要转成代码结构。"
        "保留变量名、函数名、命令和技术词；疑似英文函数名要结合上下文修正。"
        "换行=真实换行；空行=两个换行；缩进=四个空格。"
        f"当前模式：{mode}。{mode_instruction}"
    )
    glossary = combined_glossary(config)
    if glossary:
        system_prompt += (
            f" 术语表：{glossary}。如果术语表中有“错词=正确词”的映射，"
            "遇到对应错词或近音词时必须改成正确词；其他近音词也优先按术语表修正。"
        )
    if config.refine_extra_instruction:
        system_prompt += f" 用户额外要求：{config.refine_extra_instruction}"
    return system_prompt


def capture_selected_text() -> str:
    try:
        previous_clipboard = pyperclip.paste()
    except Exception:
        previous_clipboard = ""
    try:
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.12)
        selected = pyperclip.paste()
    except Exception:
        selected = ""
    try:
        pyperclip.copy(previous_clipboard)
    except Exception:
        pass
    return selected.strip()


def history_path(config: Config) -> Path:
    path = Path(config.history_file)
    if path.is_absolute():
        return path
    return app_base_dir() / path


def append_history_entry(config: Config, entry: dict) -> None:
    if not config.save_history:
        return
    path = history_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_history_entries(config: Config) -> list[dict]:
    path = history_path(config)
    if not path.exists():
        return []
    entries: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def print_history(config: Config, limit: int) -> None:
    entries = read_history_entries(config)[-limit:]
    for entry in entries:
        print(f"[{entry.get('timestamp', '')}] mode={entry.get('mode', '')}")
        print(entry.get("refined", ""))
        print()


def retry_last_history(config: Config, mode_override: str = "") -> None:
    entries = read_history_entries(config)
    if not entries:
        print("No history entries.")
        return
    entry = entries[-1]
    raw = entry.get("raw", "")
    selected_text = entry.get("selected_text", "")
    mode = mode_override or entry.get("mode", "")
    start = time.perf_counter()
    refined = refine_text(raw, config, selected_text=selected_text, mode_override=mode)
    seconds = time.perf_counter() - start
    print("\n--- retry result ---")
    print(refined)
    print("--------------------\n")
    print(f"Timing: refine={seconds:.2f}s")
    append_history_entry(
        config,
        {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "mode": mode,
            "active_app_title": entry.get("active_app_title", ""),
            "selected_text": selected_text,
            "raw": raw,
            "refined": refined,
            "timings": {"refine": seconds},
            "rms": entry.get("rms", 0.0),
            "retry_of": entry.get("timestamp", ""),
        },
    )


def print_last_diagnostics(config: Config) -> None:
    entries = read_history_entries(config)
    if not entries:
        print("No history entries.")
        return
    entry = entries[-1]
    print(json.dumps(entry, ensure_ascii=False, indent=2))


def refine_text(
    raw_text: str,
    config: Config,
    selected_text: str = "",
    mode_override: str = "",
    active_app_title: str = "",
) -> str:
    if not raw_text:
        return ""
    if not selected_text:
        snippet = find_snippet(raw_text, config)
        if snippet is not None:
            return snippet
    if not config.llm_api_key:
        return apply_text_mappings(raw_text, parse_key_value_entries(combined_glossary(config)))

    client = make_openai_client(config)
    mode = resolve_refine_mode(config, active_app_title, mode_override)
    system_prompt = build_system_prompt(config, mode)
    if selected_text:
        user_prompt = f"选中文本：\n{selected_text}\n\n语音指令：\n{raw_text}"
    else:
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
    refined = response.choices[0].message.content.strip()
    return apply_text_mappings(refined, parse_key_value_entries(combined_glossary(config)))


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


def make_asr_client(config: Config) -> OpenAI:
    api_key = config.asr_api_key
    if not api_key and config.asr_base_url and config.asr_base_url != config.llm_base_url:
        raise RuntimeError("ASR_BASE_URL is set; configure ASR_API_KEY for the ASR provider")
    api_key = api_key or config.llm_api_key
    if not api_key:
        raise RuntimeError("Online ASR requires ASR_API_KEY or LLM_API_KEY")
    kwargs = {"api_key": api_key}
    base_url = config.asr_base_url or config.llm_base_url
    if base_url:
        kwargs["base_url"] = base_url
    kwargs["http_client"] = DefaultHttpxClient(
        trust_env=False,
        timeout=config.asr_timeout_seconds,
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


def process_audio(
    path: Path,
    config: Config,
    status: NullStatus | StatusOverlay | None = None,
    selected_text: str = "",
    mode_override: str = "",
    active_app_title: str = "",
) -> None:
    status = status or NullStatus()
    total_start = time.perf_counter()
    rms = wav_rms(path)
    raw = ""
    refined = ""
    timings: dict[str, float] = {}
    mode = resolve_refine_mode(config, active_app_title, mode_override)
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
            refined = refine_text(
                raw,
                config,
                selected_text=selected_text,
                mode_override=mode,
                active_app_title=active_app_title,
            )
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
        append_history_entry(
            config,
            {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "mode": mode,
                "active_app_title": active_app_title,
                "selected_text": selected_text,
                "raw": raw,
                "refined": refined,
                "timings": timings,
                "rms": rms,
            },
        )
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


def transcribe_file(path: Path, config: Config, mode_override: str = "") -> None:
    total_start = time.perf_counter()
    rms = wav_rms(path)
    raw = ""
    refined = ""
    timings: dict[str, float] = {}
    mode = resolve_refine_mode(config, mode_override=mode_override)
    asr_start = time.perf_counter()
    raw = transcribe(path, config)
    asr_seconds = time.perf_counter() - asr_start
    timings["asr"] = asr_seconds
    print(f"Audio RMS: {rms:.6f}")
    print(f"Raw: {raw}")
    if raw:
        refine_start = time.perf_counter()
        refined = refine_text(raw, config, mode_override=mode)
        refine_seconds = time.perf_counter() - refine_start
        timings["refine"] = refine_seconds
    timings["total"] = time.perf_counter() - total_start
    print("\n--- result ---")
    print(refined)
    print("--------------\n")
    print(
        f"Timing: asr={asr_seconds:.2f}s "
        f"refine={timings.get('refine', 0.0):.2f}s "
        f"total={timings['total']:.2f}s"
    )
    save_audio_diagnostic(path, config, rms, raw=raw, refined=refined, timings=timings)
    append_history_entry(
        config,
        {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "mode": mode,
            "active_app_title": "",
            "selected_text": "",
            "raw": raw,
            "refined": refined,
            "timings": timings,
            "rms": rms,
        },
    )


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
    work_queue: queue.Queue[AudioJob] = queue.Queue()
    stopped = threading.Event()
    recording_context = {"selected_text": "", "mode_override": "", "active_app_title": ""}
    status.set_state("ready", hotkey_hint(config))
    if config.preload_asr and config.asr_provider in {"local", "funasr"}:
        threading.Thread(target=preload_asr_model, args=(config, status), daemon=True).start()

    def worker() -> None:
        while not stopped.is_set():
            try:
                job = work_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            process_audio(
                job.path,
                config,
                status,
                selected_text=job.selected_text,
                mode_override=job.mode_override,
                active_app_title=job.active_app_title,
            )

    def start_recording(selected_text: str = "", mode_override: str = "") -> None:
        if not recorder.is_recording:
            recording_context["selected_text"] = selected_text
            recording_context["mode_override"] = mode_override
            recording_context["active_app_title"] = get_active_window_title()
            recorder.start()
            if selected_text:
                status.set_state("recording", "Describe edit for selected text")

    def stop_recording() -> None:
        path = recorder.stop()
        if path:
            status.set_state("processing", "Queued")
            work_queue.put(
                AudioJob(
                    path=path,
                    selected_text=recording_context.get("selected_text", ""),
                    mode_override=recording_context.get("mode_override", ""),
                    active_app_title=recording_context.get("active_app_title", ""),
                )
            )
        recording_context["selected_text"] = ""
        recording_context["mode_override"] = ""
        recording_context["active_app_title"] = ""

    def toggle_recording() -> None:
        if recorder.is_recording:
            stop_recording()
        else:
            start_recording()

    def toggle_edit_selection() -> None:
        if recorder.is_recording:
            stop_recording()
            return
        selected_text = capture_selected_text()
        if not selected_text:
            status.set_state("error", "No selected text")
            print("No selected text captured.")
            return
        start_recording(selected_text=selected_text, mode_override="edit")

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
    if config.hotkey_edit_selection and config.hotkey_edit_selection not in registered:
        keyboard.add_hotkey(config.hotkey_edit_selection, toggle_edit_selection)
        registered.add(config.hotkey_edit_selection)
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
        load_asr_model(config)
        print(f"Timing: preload_asr={time.perf_counter() - start:.2f}s")
        status.set_state("ready", hotkey_hint(config))
    except Exception as exc:
        print(f"Failed to preload ASR: {exc}")
        status.set_state("error", f"ASR preload failed: {str(exc)[:42]}")


def load_asr_model(config: Config) -> object:
    if config.asr_provider == "funasr":
        return get_funasr_model(config)
    return get_local_whisper_model(config)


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
    parser = argparse.ArgumentParser(description=f"{APP_DISPLAY_NAME} voice input tool.")
    parser.add_argument("--once", type=float, help="Record once for N seconds, then exit.")
    parser.add_argument("--transcribe-file", type=Path, help="Transcribe an existing wav file, then exit.")
    parser.add_argument("--mode", help="Override REFINE_MODE for this command.")
    parser.add_argument("--history", type=int, help="Print the last N history entries, then exit.")
    parser.add_argument("--retry-last", action="store_true", help="Re-run correction for the last history entry.")
    parser.add_argument("--diagnostics-last", action="store_true", help="Print the latest history diagnostics JSON.")
    parser.add_argument("--self-test-asr", action="store_true", help="Load the local ASR model, then exit.")
    parser.add_argument("--self-test-imports", action="store_true", help="Step through native ASR imports, then exit.")
    parser.add_argument("--self-test-startup", action="store_true", help="Load config and basic UI dependencies, then exit.")
    args = parser.parse_args()
    if args.history:
        print_history(config, args.history)
    elif args.retry_last:
        retry_last_history(config, args.mode or "")
    elif args.diagnostics_last:
        print_last_diagnostics(config)
    elif args.self_test_startup:
        if config.show_overlay:
            import tkinter  # noqa: F401
        print("startup self-test ok")
    elif args.self_test_asr:
        start = time.perf_counter()
        load_asr_model(config)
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
    elif args.transcribe_file:
        transcribe_file(args.transcribe_file, config, mode_override=args.mode or "")
    elif args.once:
        record_once(args.once, config)
    else:
        run_hotkey_loop(config)


if __name__ == "__main__":
    log_path = app_base_dir() / f"{APP_SLUG}.log"
    try:
        main()
    except Exception as exc:
        if not _LOGGING_READY:
            setup_logging()
        logging.exception("fatal startup error")
        show_fatal_error(exc, log_path)
        raise
