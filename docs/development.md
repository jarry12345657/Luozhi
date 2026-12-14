# KouScribe Development Notes

## Architecture

`app.py` is intentionally compact:

- `Config` reads `.env`.
- `Recorder` captures 16 kHz mono wav audio.
- `transcribe()` routes to local faster-whisper, FunASR, or OpenAI-compatible ASR.
- `refine_text()` applies snippets, mode prompts, glossary rules, and LLM correction.
- `process_audio()` records timing, emits text, saves diagnostics, and appends history.
- `shortcuts.py` handles right Alt chords; `run_hotkey_loop()` serializes recording, editing, translation and retry.
- `desktop_ui.py` owns Tk and renders queued state on the main thread. See [desktop 0.2](desktop-0.2.md).

## Configuration Files

`.env` remains private and ignored by git. `.env.example` documents safe defaults.

Optional text files can be placed next to `app.py` or next to the packaged EXE:

- `glossary.txt`: terms and mappings, one entry per line or separated by `;`.
- `snippets.txt`: trigger snippets in `trigger=value` format.

Examples:

```text
AI电话
三电=3D
包存=保存
```

```text
插入日报=今日完成：\n\n遇到问题：\n\n明日计划：
插入签名=谢谢。\n张三
```

## Testing

Run pure unit tests:

```powershell
.\.venv310\Scripts\python.exe -m unittest discover -s tests
```

Run startup/import checks:

```powershell
.\.venv310\Scripts\python.exe app.py --self-test-startup
.\.venv310\Scripts\python.exe app.py --self-test-imports
```

Run a real wav regression:

```powershell
.\.venv310\Scripts\python.exe app.py --transcribe-file E:\jhr\test\20260527_150907_typeless_ophj3o8n.wav
```

Run packaged EXE checks after building:

```powershell
.\kouscribe.exe --self-test-startup
.\kouscribe.exe --self-test-ui
.\kouscribe.exe --self-test-imports
.\kouscribe.exe --self-test-asr .\sample.wav
```

## Packaging

Use a clean build environment that does not include FunASR or torch:

```powershell
.\build_cxfreeze.ps1 -SkipModelDownload -PythonExe D:\Python310\python.exe -VenvDir .venv-build
```

Then copy a private `.env` beside the EXE for local testing only. Do not commit `.env`.

The packaged output is:

```text
artifacts\release-<timestamp>\kouscribe\kouscribe.exe
```

## Release Checklist

- `git status` does not show `.env`.
- Unit tests pass.
- Startup/import self-tests pass.
- Real wav regression runs successfully.
- The final commit contains source, docs, tests, and safe examples only.
