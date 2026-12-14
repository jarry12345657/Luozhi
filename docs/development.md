# 落纸 Luozhi Development Notes

## Architecture

`app.py` is intentionally compact:

- `Config` reads `.env`.
- `Recorder` captures 16 kHz mono wav audio.
- `transcribe()` routes to local faster-whisper, FunASR, or OpenAI-compatible ASR.
- `refine_text()` applies snippets, mode prompts, glossary rules, and LLM correction.
- For ordinary dictation, `looks_like_reply()` compares mapped text with local cleanup before delivery. New commitments, lost requests, added answers or excessive changes trigger a local fallback, not a second network call. Explicit questions, selection editing, translation and code generation have separate output contracts. Use synthetic cases in `tests/test_desktop.py`, never personal recordings or logs.
- `process_audio()` records timing, emits text, saves diagnostics, and appends history.
- `shortcuts.py` handles right Alt chords; `run_hotkey_loop()` serializes recording, editing, translation and retry.
- `qt_ui.py` connects the main-thread Qt Quick windows in `ui/` to the recorder and pipeline through queued events. The shared meter, tray and optional Tk fallback live in `desktop_ui.py`. Select Tk with `KOUSCRIBE_UI=tk`. Icons in `ui/icons/` are from Lucide, with the license alongside.
- `brand.py` contains the display names and resolves packaged assets. The panel uses `ui/luozhi.svg`; small Windows icons and `tray.png` use the high-contrast `ui/luozhi-small.svg` variant. The multi-size `ui/luozhi.ico` is also embedded in the executable.
- Run `python preview_ui.py` for a standalone mock-data preview. To render all states on Windows without opening live windows use the commands below. The design name is not used for the install path, mutex, log names or credentials.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QUICK_BACKEND = 'software'
python preview_ui.py --render artifacts/luozhi
Remove-Item Env:QT_QPA_PLATFORM,Env:QT_QUICK_BACKEND
```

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
