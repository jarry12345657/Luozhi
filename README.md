# typeless-lite

最小版语音输入工具：录音、转写、口语纠错格式化、复制并粘贴到当前光标。

## 安装

```powershell
cd E:\jhr\typeless-lite
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

本地 ASR 默认使用 `faster-whisper` 的 `small` 模型，首次运行会下载模型。

## 配置

编辑 `.env`：

```env
ASR_PROVIDER=local
ASR_MODEL=base
ASR_LANGUAGE=zh
ASR_DEVICE=cpu
ASR_COMPUTE_TYPE=int8
ASR_BEAM_SIZE=1
MIN_AUDIO_RMS=0.003
HF_ENDPOINT=https://hf-mirror.com
HF_HUB_DISABLE_XET=1
LLM_BASE_URL=https://token.sensenova.cn/v1
LLM_API_KEY=你的模型服务key
LLM_MODEL=deepseek-v4-flash
LLM_TIMEOUT_SECONDS=12
LLM_MAX_RETRIES=0
REFINE_FALLBACK_TO_RAW=1
```

如果不配置 `LLM_API_KEY`，程序只做语音转文字，不做纠错格式化。

默认启动时会预加载本地 ASR 模型，避免第一次按键后等待太久：

```env
PRELOAD_ASR=1
```

如果你的 Windows 系统代理指向了不可用端口，安装依赖时可以先执行：

```powershell
$env:NO_PROXY="*"
$env:no_proxy="*"
```

## 使用

热键模式：

```powershell
python app.py
```

- `F8`：开始/停止录音
- `F9`：退出

热键可以在 `.env` 里改：

```env
HOTKEY_START=
HOTKEY_STOP=
HOTKEY_TOGGLE=f8
HOTKEY_EXIT=f9
```

`HOTKEY_TOGGLE` 是开始/停止切换键。默认只用 `F8` 控制录音，用 `F9` 退出。你也可以设置 `HOTKEY_START` 和 `HOTKEY_STOP`，改成独立的开始键和停止键。

默认会显示一个小悬浮窗：

- `Ready`：等待热键
- `Listening`：正在录音，下面的音量条会跟随声音跳动
- `Processing`：正在转写、纠错或粘贴，进度条会滚动
- `Done`：结果已复制并粘贴到当前光标

如果不想显示悬浮窗，把 `.env` 改成：

```env
SHOW_OVERLAY=0
```

单次测试：

```powershell
python app.py --once 5
```

## 纠错范围

当前只做这几件事：

- 修正 ASR 里的错别字、同音词和口音误识别
- 补标点、规范中英文空格
- 按语义自动分段，长内容不会强行压成一整句
- 保留变量名、函数名、文件名、命令和代码符号
- 把“换行”“缩进”转成真实换行和四个空格

## 打包 EXE

可以打包成 Windows 可执行程序。默认使用 `onedir` 形式，输出目录里会包含 EXE、依赖文件、`.env.example`，以及可选的本地 ASR 权重。

```powershell
cd E:\jhr\typeless-lite
.\build_exe.ps1
```

如果只想先测试打包流程，不下载 ASR 权重：

```powershell
.\build_exe.ps1 -SkipModelDownload
```

输出位置：

```text
E:\jhr\typeless-lite\dist\typeless-lite\typeless-lite.exe
```

发给别人时，压缩整个 `dist\typeless-lite` 文件夹。对方需要把 `.env.example` 复制成 `.env`，填自己的 API Key。

如果双击后闪退，先运行 `run_typeless_debug.bat`。它会保留窗口并打印 `typeless-lite.log`，方便定位缺 DLL、配置错误或启动异常。

## 基准测试

可以用同一段音频测试 ASR 速度、LLM 纠错耗时和识别误差：

```powershell
.\.venv\Scripts\python.exe scripts\benchmark_pipeline.py --models tiny,base,small --language zh --case "audio.wav|期望文本"
```

只测 ASR，不调用 LLM：

```powershell
.\.venv\Scripts\python.exe scripts\benchmark_pipeline.py --models base --language zh --skip-refine --case "audio.wav|期望文本"
```
