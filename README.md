# 落纸 Luozhi

![落纸 Luozhi：言出有声，落纸成文。Speak freely. Write beautifully.](docs/luozhi-brand.png)

落纸是一个面向中文口语化编程和日常输入的 Windows 工具。它支持本地或在线转写、纠错分段、语音提问、翻译和自动粘贴。

从 0.3.1 起，KouScribe（口述栈）更名为落纸 Luozhi。为兼容现有安装，程序仍叫 `kouscribe.exe`，原目录、`.env`、词典和历史记录位置不变。旧版设计见 [0.2 体验与技术方案](docs/desktop-0.2.md)。

对外宣讲与产品技术方案页面：

```text
docs/kouscribe-product-brief.html
```

直接用浏览器打开即可查看动态流程、真实效果对比、技术架构、部署安全和测试结果。

## 功能

- `右 Alt`：点按一次开始，再点按一次结束。不要按住说话
- `右 Alt + 空格`：选中文字后说“改成正式语气”或“解释这个词”；无选区时直接提问。松开组合键开始，再点按右 Alt 完成
- `右 Alt + 右 Shift`：开始翻译，点按右 Alt 完成。默认译成英语
- `Esc`：录音期间放弃本次录音
- `F9`：退出程序
- 待机时隐藏悬浮条。录音时显示自适应波形、时长、识别和整理阶段；左侧停止，右侧 × 取消，结束自动收起
- 在 Windows 通知区域找带朱红圆点的墨绿色声波图标（可能在隐藏图标里）。左键打开输入设置，右键进入设置、历史、术语表、快捷键或退出
- 支持纠错、补标点、按语义分段
- 支持输出模式：普通、聊天、正式、邮件、笔记、代码、英文翻译
- 支持业务术语表、错词映射和语音快捷短语
- 支持按当前窗口标题自动切换输出模式
- 支持历史记录、重试上一条纠错、查看最新诊断
- 可选保存每次录音和诊断文本，方便排查录音、ASR 和配置问题

## 桌面界面与听写保护

0.3 使用 PySide6 / Qt Quick。托盘左键打开输入页，可测试麦克风、保存输出与隐私设置，或关闭自动粘贴。历史页上下对照整理结果与原始识别。设置 `KOUSCRIBE_UI=tk` 并重启可回到旧版界面。

- 右 Alt 听写时，问题和命令都是要输入的文字。例如“请检查一下接口”不应变成“接口已检查”。程序会检查人称反转、请求或疑问丢失、复述后追加回答等情况，发现异常后使用本地整理的转写，保留术语替换，不再次请求模型。该检查不能保证发现所有语义错误。
- 需要模型回答时用右 Alt + 空格。翻译和选区编辑各自独立，明确口述函数结构仍支持代码生成。
- 源码版另有设计预览：`python preview_ui.py`。示例记录、词典和试音都是模拟数据，不使用麦克风或模型，不修改正式设置。

## 快速运行

首次使用：关闭占用右 Alt 的其他语音工具，解压整个分发包，在 `kouscribe.exe` 旁放置自己的 `.env`。可从 `.env.example` 开始（本地 Whisper），或用 `env.mimo-token-plan.example`（小米识别和 Flash 整理共用一个 Token Plan，仅需填 `ASR_API_KEY`）。没有可用文字模型时仅做转写、基础清理、术语替换和模板展开，无法提问、编辑和翻译。

源码运行（在仓库根目录，Python 3.10 x64）：

```powershell
py -3.10 -m venv .venv310
.\.venv310\Scripts\python.exe -m pip install -r requirements.txt
.\.venv310\Scripts\python.exe app.py
```

打包版运行：

```powershell
.\kouscribe.exe
```

如果程序一闪而过，运行调试脚本：

```powershell
.\run_kouscribe_debug.bat
```

调试脚本会保留窗口，并输出 `kouscribe.log`。

## 配置

复制 `.env.example` 为 `.env`，然后填模型服务配置：

```env
LLM_BASE_URL=https://token.sensenova.cn/v1
LLM_API_KEY=你的模型服务 key
LLM_MODEL=sensenova-6.8-flash-lite
LLM_REASONING_EFFORT=none
```

`.env` 是私人配置，不能提交到 GitHub。上述配置用于独立的文字服务。切换其他服务前检查该服务支持的参数，默认可留空 `LLM_REASONING_EFFORT`。

### 低延迟听写

使用小米语音时可启用以下选项，重启生效：

```env
MIMO_TEXT_MODEL=mimo-v2.6-flash
DICTATION_BUDGET_SECONDS=3
REFINE_FALLBACK_TO_RAW=1
```

- 设置 `MIMO_TEXT_MODEL` 后，识别和文字处理均使用小米的 `ASR_BASE_URL` 与 `ASR_API_KEY`，关闭思考，不使用独立的 `LLM_*` 地址、模型与 Key。清空该项即可恢复独立的文字服务。不会自动升级到 Pro。
- 普通听写的整理阶段最多等 3 秒（不含录音和识别）。超时后用本地术语替换、有限的填充词清理与分段，不再次粘贴。语音编辑、问答、翻译、历史重试、命令行文件测试仍按模型自身超时执行。
- 将等待时间改成 `0` 可跳过普通听写的文字模型，不再自动生成代码；在线语音识别仍会请求小米。关闭 `REFINE_FALLBACK_TO_RAW` 会取消此等待上限及本地回退。
- 选择语音输入前先点入目标输入框。窗口未变化时发送 Ctrl+V，目标应用需要支持粘贴。历史中的 `delivery` 标明发出粘贴、只复制或预览；程序无法确认第三方应用实际接收的内容。

## 热键

```env
HOTKEY_START=
HOTKEY_STOP=
HOTKEY_TOGGLE=right alt
HOTKEY_EDIT_SELECTION=right alt+space
HOTKEY_TRANSLATE=right alt+right shift
HOTKEY_EXIT=f9
TRANSLATE_TARGET=英语
INPUT_DEVICE=
```

升级时已有的 `.env` 优先。修改上述热键后重启，设置页「快捷键」可核对。需要独立的开始、停止键时，将 `HOTKEY_TOGGLE` 置空，再填 `HOTKEY_START` 和 `HOTKEY_STOP`。右 Alt 专用于落纸，依赖 AltGr 输入特殊字符的键盘建议改用 F8、F7 等并清空不需要的组合键。

听写结果出来时，若已切换窗口，默认只复制，可回到原窗口按 `Ctrl+V`；同一窗口使用当时的光标位置。选区编辑会复核窗口和选中的文字，发生变化时仅预览。若应用不支持 Ctrl+C，将无法捕获选区。请勿在密码框或敏感内容上使用。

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
prompt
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

设置页「术语表」编辑的是这个文件，保存后下次请求生效，无须重启。内联 `REFINE_GLOSSARY` 仍可在 `.env` 单独配置。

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

整句说“插入日报”或“帮我插入日报模板”时会直接输出模板；在较长段落中提及模板不会丢弃上下文。

## App 自动模式

```env
APP_PROFILE_RULES=Codex=auto;Code=code;Visual Studio=code;Cursor=code;PyCharm=code;IDEA=code;微信=chat;WeChat=chat;Outlook=email
```

在 `auto` 模式下按标题顺序匹配第一条规则。用编程助手时建议在「输入」选择「编程需求」或把 `Codex=prompt;Cursor=prompt;` 放在规则最前面。口述函数体时选「口述代码」。

## 历史和诊断

```env
SAVE_HISTORY=1
HISTORY_FILE=history.jsonl
HISTORY_DAYS=0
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

启用 `SAVE_AUDIO` 后，录音和诊断（含识别失败）保存为 `.wav` 和同名 `.txt`，可用于排查麦克风或 ASR 问题。历史可能含窗口标题、选区、原文和整理结果。历史天数 0 不限，非零时在写入新历史时清理过期记录，不清理录音。关闭保存不删除已有文件。在线 ASR 会发送音频；在线文字模型会接收转写及相应模式下的选区和术语。试音不保存、不上传。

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
.\kouscribe.exe --self-test-startup
.\kouscribe.exe --self-test-ui
.\kouscribe.exe --self-test-imports
.\kouscribe.exe --self-test-asr .\sample.wav
```

## 打包

推荐使用 `cx_Freeze`。PyInstaller 在本机曾复现 native 访问冲突，不作为推荐分发方式。

```powershell
.\build_cxfreeze.ps1 -SkipModelDownload -PythonExe D:\Python310\python.exe -VenvDir .venv-build
```

输出目录：

```text
artifacts\release-时间戳\kouscribe
```

只压缩新构建的干净文件夹，切勿压缩已使用的安装目录。首次打包没有模型时去掉 `-SkipModelDownload`，脚本会下载默认的 base 模型。在线自检必须指定非静音 WAV；本地不传 WAV 时只加载模型。

## 安全

- 不要提交 `.env`
- 不要把带 API Key 的 `.env` 放进公开压缩包
- `glossary.txt` 和 `snippets.txt` 可能包含私人项目名，默认 ignored
