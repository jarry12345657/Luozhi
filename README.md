# KouScribe（口述栈）

KouScribe（口述栈）是一个面向中文口语化编程和日常输入的轻量语音输入工具。它会录音、本地 ASR 转写、调用 LLM 纠错格式化，然后复制并粘贴到当前光标位置。

对外宣讲与产品技术方案页面：

```text
docs/kouscribe-product-brief.html
```

直接用浏览器打开即可查看动态流程、真实效果对比、技术架构、部署安全和测试结果。

## 功能

- `F8`：开始/停止录音，并把结果粘贴到当前输入框
- `F7`：编辑当前选中文本。先选中文本，按 `F7`，说编辑要求，再按 `F7` 应用
- `F9`：退出程序
- 悬浮窗显示 Ready / Listening / Processing / Done
- 录音时显示音量条，处理时显示进度状态
- 支持纠错、补标点、按语义分段
- 支持输出模式：普通、聊天、正式、邮件、笔记、代码、英文翻译
- 支持业务术语表、错词映射和语音快捷短语
- 支持按当前窗口标题自动切换输出模式
- 支持历史记录、重试上一条纠错、查看最新诊断
- 可选保存每次录音和诊断文本，方便排查录音、ASR 和配置问题

## 快速运行

源码运行：

```powershell
cd E:\jhr\typeless-lite
.\.venv310\Scripts\python.exe app.py
```

打包版运行：

```powershell
E:\jhr\typeless-lite\dist-cxfreeze\kouscribe\kouscribe.exe
```

如果程序一闪而过，运行调试脚本：

```powershell
E:\jhr\typeless-lite\dist-cxfreeze\kouscribe\run_kouscribe_debug.bat
```

调试脚本会保留窗口，并输出 `kouscribe.log`。

## 配置

复制 `.env.example` 为 `.env`，然后填模型服务配置：

```env
LLM_BASE_URL=https://token.sensenova.cn/v1
LLM_API_KEY=你的模型服务 key
LLM_MODEL=deepseek-v4-flash
```

`.env` 是私人配置，不能提交到 GitHub。

## 热键

```env
HOTKEY_START=
HOTKEY_STOP=
HOTKEY_TOGGLE=f8
HOTKEY_EDIT_SELECTION=f7
HOTKEY_EXIT=f9
```

默认使用 `F8` 作为开始/停止，`F7` 编辑选中文本，`F9` 退出。

## ASR 配置

默认轻量配置：

```env
ASR_PROVIDER=local
ASR_MODEL=base
ASR_LANGUAGE=zh
ASR_DEVICE=cpu
ASR_COMPUTE_TYPE=int8
ASR_BEAM_SIZE=3
ASR_HOTWORDS=
ASR_INITIAL_PROMPT=
ASR_CONDITION_ON_PREVIOUS_TEXT=0
ASR_VAD_FILTER=0
PRELOAD_ASR=0
```

`ASR_PROVIDER=local` 使用 faster-whisper，CPU 上速度较快，但中文业务词容易听错。中文术语优先放在 `glossary.txt`，不要默认放进 `ASR_HOTWORDS`，因为实测中文热词可能导致 faster-whisper 变慢或重复。

高准确率源码模式可试 FunASR：

```env
ASR_PROVIDER=funasr
ASR_MODEL=paraformer-zh
```

安装 FunASR 依赖：

```powershell
.\.venv310\Scripts\python.exe -m pip install -r requirements-funasr.txt
.\.venv310\Scripts\python.exe -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
```

FunASR 更适合中文口语，但加载慢、内存占用高，不作为默认打包版方案。

另一台电脑本地识别差时，建议优先切在线 ASR。当前已支持 OpenAI 兼容的 `/v1/audio/transcriptions` 接口，ASR 和 LLM 可以使用不同的 key 与 base URL：

```env
ASR_PROVIDER=openai
ASR_BASE_URL=https://api.senseaudio.cn/v1
ASR_API_KEY=你的在线ASRKey
ASR_MODEL=senseaudio-asr-lite-1.5-260319
ASR_LANGUAGE=zh
ASR_TIMEOUT_SECONDS=30
ASR_RESPONSE_FORMAT=text
ASR_EXTRA_BODY='{"enable_punctuation":true}'
```

SenseAudio 可按需要把 `ASR_MODEL` 换成 `senseaudio-asr-1.5-260319` 或 `senseaudio-asr-pro-1.5-260319`。如果改用 OpenAI，把 `ASR_BASE_URL` 留空或改成 OpenAI 兼容地址，`ASR_MODEL` 可设为 `gpt-4o-transcribe` 或 `whisper-1`。

小米 MiMo Token Plan ASR 使用 OpenAI 兼容的 `/v1/chat/completions` 接口，但音频请求格式与 `/audio/transcriptions` 不同，因此使用独立 provider：

```env
ASR_PROVIDER=mimo
ASR_BASE_URL=https://token-plan-cn.xiaomimimo.com/v1
ASR_API_KEY=你的TokenPlanKey
ASR_MODEL=mimo-v2.5-asr
ASR_LANGUAGE=auto
ASR_TIMEOUT_SECONDS=60
```

`ASR_LANGUAGE=auto` 适合中文夹英文的编程口述。不同订阅区域必须使用 Token Plan 页面显示的对应 Base URL。可以直接复制 `env.mimo-token-plan.example` 为 `.env` 后填写 key。

## 输出模式

```env
REFINE_MODE=auto
REFINE_EXTRA_INSTRUCTION=
```

可用模式：

```text
auto
plain
chat
formal
email
notes
code
translate_en
```

临时用命令指定模式：

```powershell
.\.venv310\Scripts\python.exe app.py --transcribe-file E:\jhr\test\sample.wav --mode code
```

## 编程术语表

`.env` 中启用术语表文件：

```env
REFINE_GLOSSARY_FILE=glossary.txt
```

`glossary.txt` 放在源码目录或 exe 同级目录。写法：

```text
Git
GitHub
Python
API
接口
接口文档
JSON
HTTP

吉特=Git
派森=Python
诶屁艾=API
杰森=JSON
康菲格=Config
普须=push
普尔=pull
康密特=commit
```

规则：

- 只写一个词：告诉 LLM 这是常用技术词，优先保留或修正成这个词
- 写 `错词=正确词`：强制把常见误识别改成正确写法

改完 `glossary.txt` 后需要重启程序。

## 快捷短语

`.env` 中启用快捷短语文件：

```env
SNIPPETS_FILE=snippets.txt
```

`snippets.txt` 示例：

```text
插入日报=今日完成：\n\n遇到问题：\n\n明日计划：
插入签名=谢谢。\n张三
```

说“插入日报”时会直接输出配置好的模板。

## App 自动模式

```env
APP_PROFILE_RULES=Code=code;Visual Studio=code;Cursor=code;PyCharm=code;IDEA=code;微信=chat;WeChat=chat;Outlook=email
```

当当前窗口标题包含 `Code`、`Cursor`、`PyCharm` 等关键字时，会自动偏向 `code` 模式；微信偏向 `chat`，Outlook 偏向 `email`。

## 历史和诊断

```env
SAVE_HISTORY=1
HISTORY_FILE=history.jsonl
SAVE_AUDIO=1
SAVE_AUDIO_DIR=recordings
```

查看历史：

```powershell
.\.venv310\Scripts\python.exe app.py --history 5
```

重试上一条纠错：

```powershell
.\.venv310\Scripts\python.exe app.py --retry-last
```

查看最新诊断：

```powershell
.\.venv310\Scripts\python.exe app.py --diagnostics-last
```

每次录音后会在 `recordings` 目录保存 `.wav` 和同名 `.txt`。`.txt` 包含 RMS 音量、ASR 原文、纠错后文本和各阶段耗时。

## 自检和测试

源码测试：

```powershell
.\.venv310\Scripts\python.exe -m unittest discover -s tests
.\.venv310\Scripts\python.exe -m py_compile app.py
.\.venv310\Scripts\python.exe app.py --self-test-startup
.\.venv310\Scripts\python.exe app.py --self-test-imports
```

测试已有 wav 文件，不复制也不粘贴：

```powershell
.\.venv310\Scripts\python.exe app.py --transcribe-file E:\jhr\test\20260527_150907_typeless_ophj3o8n.wav
```

打包版自检：

```powershell
.\dist-cxfreeze\kouscribe\kouscribe.exe --self-test-startup
.\dist-cxfreeze\kouscribe\kouscribe.exe --self-test-imports
.\dist-cxfreeze\kouscribe\kouscribe.exe --self-test-asr
```

## 打包

推荐使用 `cx_Freeze`。PyInstaller 在本机曾复现 native 访问冲突，不作为推荐分发方式。

```powershell
.\build_cxfreeze.ps1 -SkipModelDownload -PythonExe D:\Python310\python.exe -VenvDir .venv-build
```

输出目录：

```text
E:\jhr\typeless-lite\dist-cxfreeze\kouscribe
```

发给别人时压缩整个 `dist-cxfreeze\kouscribe` 文件夹。对方解压后，把 `.env.example` 复制成 `.env`，填自己的 `LLM_API_KEY`，然后运行 `kouscribe.exe`。

## 安全

- 不要提交 `.env`
- 不要把带 API Key 的 `.env` 放进公开压缩包
- `glossary.txt` 和 `snippets.txt` 可能包含私人项目名，默认 ignored
