# typeless-lite

最小版语音输入工具：录音、本地 ASR 转写、LLM 纠错格式化、复制并粘贴到当前光标位置。

## 功能

- `F8`：开始/停止录音
- `F9`：退出程序
- 小悬浮窗显示 Ready / Listening / Processing / Done
- 录音时显示音量条
- 处理时显示进度状态
- LLM 会尽量纠错、补标点，并按语义自动分段
- 可选保存每次录音和诊断文本，方便排查录音/ASR/配置问题

## 配置

复制 `.env.example` 为 `.env`，然后填自己的模型服务配置：

```env
LLM_BASE_URL=https://token.sensenova.cn/v1
LLM_API_KEY=你的模型服务 key
LLM_MODEL=deepseek-v4-flash
```

本地 ASR 默认配置：

```env
ASR_PROVIDER=local
ASR_MODEL=base
ASR_LANGUAGE=zh
ASR_DEVICE=cpu
ASR_COMPUTE_TYPE=int8
ASR_BEAM_SIZE=1
PRELOAD_ASR=0
```

打包版默认关闭 `PRELOAD_ASR`，避免部分 Windows 机器启动阶段加载 ASR 原生 DLL 后直接退出。第一次按 `F8` 后会加载模型，可能等待几秒。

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
