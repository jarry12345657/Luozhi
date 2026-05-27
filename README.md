# typeless-lite

最小版语音输入工具：录音、本地 ASR 转写、LLM 纠错格式化、复制并粘贴到当前光标位置。

## 功能

- `F8`：开始/停止录音
- `F7`：对当前选中文本录制编辑指令，再按一次应用改写
- `F9`：退出程序
- 小悬浮窗显示 Ready / Listening / Processing / Done
- 录音时显示音量条
- 处理时显示进度状态
- LLM 会尽量纠错、补标点，并按语义自动分段
- 支持输出模式：普通、聊天、正式、邮件、笔记、代码、英文翻译
- 支持业务术语表、错词映射和语音快捷短语
- 支持按当前窗口标题自动切换输出模式
- 支持历史记录、重试上一条纠错、查看最新诊断
- 可选保存每次录音和诊断文本，方便排查录音/ASR/配置问题

## 配置

复制 `.env.example` 为 `.env`，然后填自己的模型服务配置：

```env
LLM_BASE_URL=https://token.sensenova.cn/v1
LLM_API_KEY=你的模型服务 key
LLM_MODEL=deepseek-v4-flash
```

热键配置：

```env
HOTKEY_START=
HOTKEY_STOP=
HOTKEY_TOGGLE=f8
HOTKEY_EDIT_SELECTION=f7
HOTKEY_EXIT=f9
```

本地 ASR 默认配置：

```env
ASR_PROVIDER=local
ASR_MODEL=base
ASR_LANGUAGE=zh
ASR_DEVICE=cpu
ASR_COMPUTE_TYPE=int8
ASR_BEAM_SIZE=3
ASR_HOTWORDS=
ASR_INITIAL_PROMPT=
ASR_CONDITION_ON_PREVIOUS_TEXT=1
ASR_VAD_FILTER=0
PRELOAD_ASR=0
```

`ASR_PROVIDER=local` 使用 faster-whisper，CPU 上速度快，但中文业务词容易听错。`ASR_PROVIDER=funasr` 使用 FunASR 中文模型，更重、加载更慢，但对中文口语更稳：

```env
ASR_PROVIDER=funasr
ASR_MODEL=paraformer-zh
```

也可以试：

```env
ASR_PROVIDER=funasr
ASR_MODEL=iic/SenseVoiceSmall
```

源码运行时如果要启用 FunASR，需要额外安装：

```powershell
.\.venv310\Scripts\python.exe -m pip install -r requirements-funasr.txt
.\.venv310\Scripts\python.exe -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
```

打包版默认关闭 `PRELOAD_ASR`，避免部分 Windows 机器启动阶段加载 ASR 原生 DLL 后直接退出。第一次按 `F8` 后会加载模型，可能等待几秒。

如果识别经常把业务词听错，优先配置热词，而不是直接换更大的模型：

```env
ASR_HOTWORDS=
ASR_INITIAL_PROMPT=
```

`ASR_HOTWORDS` 默认建议留空。faster-whisper 的中文热词在部分音频上会明显变慢并重复输出；如果要用，只建议先放 `AI 3D NC` 这类英文或数字术语。`ASR_INITIAL_PROMPT` 也建议留空，它可能让 faster-whisper 变慢并重复输出。中文业务词优先交给 LLM 纠错，或者切换到 `ASR_PROVIDER=funasr`。

LLM 纠错可配置业务术语表：

```env
REFINE_GLOSSARY=AI电话 电话产品 基于 3D 产品 保存 NC 文件 问题；隔点化=AI电话；格点化=AI电话；各电化=AI电话；各电话=AI电话；三电=3D；包存=保存；恩西=NC；恩西问题=NC 文件
```

模式、术语文件、快捷短语、App 规则和历史：

```env
REFINE_MODE=auto
REFINE_EXTRA_INSTRUCTION=
REFINE_GLOSSARY_FILE=glossary.txt
SNIPPETS=插入日报=今日完成：\n\n明日计划：
SNIPPETS_FILE=snippets.txt
APP_PROFILE_RULES=Code=code;Visual Studio=code;微信=chat;WeChat=chat;Outlook=email
SAVE_HISTORY=1
HISTORY_FILE=history.jsonl
```

`glossary.txt` 示例：

```text
AI电话
三电=3D
包存=保存
```

`snippets.txt` 示例：

```text
插入日报=今日完成：\n\n明日计划：
插入签名=谢谢。\n张三
```

排查识别质量时，可以打开录音保存：

```env
SAVE_AUDIO=1
SAVE_AUDIO_DIR=recordings
```

每次录音后会在 `recordings` 目录保存 `.wav` 和同名 `.txt`。`.txt` 里有 RMS 音量、ASR 原文、纠错后文本和各阶段耗时。

## 源码运行

```powershell
cd E:\jhr\typeless-lite
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python app.py
```

如果系统代理导致 pip 下载异常，可以先执行：

```powershell
$env:NO_PROXY="*"
$env:no_proxy="*"
```

## 自检

```powershell
python app.py --self-test-startup
python app.py --self-test-imports
python app.py --self-test-asr
```

也可以录 5 秒做一次完整流程测试：

```powershell
python app.py --once 5
```

已有 wav 文件时可以直接测试，不会复制或粘贴：

```powershell
python app.py --transcribe-file E:\jhr\test\20260527_150907_typeless_ophj3o8n.wav
```

查看历史、重试上一条纠错、查看最新诊断：

```powershell
python app.py --history 5
python app.py --retry-last
python app.py --diagnostics-last
python app.py --transcribe-file E:\jhr\test\20260527_150907_typeless_ophj3o8n.wav --mode code
```

## 打包

目前推荐使用 `cx_Freeze` 版本。PyInstaller 版本在本机复现出 `WhisperModel(...)` 创建时 native 访问冲突，不建议发给别人。

推荐打包命令：

```powershell
.\build_cxfreeze.ps1 -SkipModelDownload -PythonExe D:\Python310\python.exe -VenvDir .venv310
```

输出目录：

```text
E:\jhr\typeless-lite\dist-cxfreeze\typeless-lite
```

发给别人时压缩整个 `dist-cxfreeze\typeless-lite` 文件夹。对方解压后，把 `.env.example` 复制成 `.env`，填自己的 `LLM_API_KEY`，然后运行 `typeless-lite.exe`。

## 打包版自检

```powershell
.\dist-cxfreeze\typeless-lite\typeless-lite.exe --self-test-startup
.\dist-cxfreeze\typeless-lite\typeless-lite.exe --self-test-imports
.\dist-cxfreeze\typeless-lite\typeless-lite.exe --self-test-asr
```

如果双击异常，先运行：

```powershell
.\dist-cxfreeze\typeless-lite\run_typeless_debug.bat
```

它会保留窗口，并输出 `typeless-lite.log` 方便定位。
