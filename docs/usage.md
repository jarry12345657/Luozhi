# 落纸使用手册

[返回快速开始](../README.md) · [隐私与反馈](../SECURITY.md)

## 一次听写经过哪里

| 你看见的阶段 | 程序在做什么 | 出错时先看什么 |
| --- | --- | --- |
| 正在听写 | 从选定麦克风录入，在悬浮条显示音量和时长 | 没有波形：在「语音输入」中试音、选设备、检查系统权限 |
| 语音识别 | 将整段录音交给语音模型（ASR），得到原文 | 原文就有错：先检查麦克风、环境噪声、语言和识别模型 |
| 纠错与分段 | 文字模型（LLM）整理原文，应用个人词典 | 原文对、结果错：先看个人词典和输出风格；可从历史重新整理 |
| 已发送粘贴 | 对仍在前台的原窗口发送 Ctrl+V | 检查光标、权限、应用是否支持粘贴，或手动按 Ctrl+V |

每次**结束录音后**才开始识别，不是边说边出字。试音只在本机看电平，不写录音、不发请求。普通听写时不会在后台替你操作其他程序。原窗口内换标签页、点到另一个输入框等情况无法可靠判断，在结果出来前尽量不要移动光标。

## 配置与升级

在程序目录编辑 UTF-8 的 `.env`，改完按 F9 退出后重启。界面中的「保存设置」立即更新相关项目，不需要重启。系统环境变量优先于同名文件项。不要把密钥写进源码、模板、词典或截图。

- 默认识别是本地 Whisper。三个公开模板分别是 `.env.example`、`env.mimo-token-plan.example`、`env.online-asr.example`。**选其中一个**复制成 `.env`，不要把三份拼到一起。
- 从旧版升级时先退出所有旧实例，备份 `.env`、词典、快捷短语、历史和录音。把私人文件放在新版 `Luozhi.exe` 旁，核对自定义绝对路径，重建快捷方式。不要混用两版的 `lib` 或 `ui`，也不要同时运行两版程序。
- 从 0.3.3 起程序统一使用 `Luozhi.exe` 和 `luozhi.log`，自定义的界面设置请使用 `LUOZHI_UI`。模型、密钥和热键的配置项无需更名。
- 桌面界面默认 Qt Quick。图形兼容问题可尝试 `LUOZHI_UI=tk` 回到精简界面。`SHOW_OVERLAY=0` 会同时关闭悬浮条和托盘界面，通常保持 `1`。

## 选择语音和文字模型

### 本地 Whisper

```dotenv
ASR_PROVIDER=local
ASR_MODEL=base
ASR_LANGUAGE=zh
ASR_DEVICE=cpu
ASR_COMPUTE_TYPE=int8
ASR_BEAM_SIZE=3
LLM_API_KEY=
MIMO_TEXT_MODEL=
```

模型查找顺序：`ASR_MODEL_PATH` 指定的目录 → 程序目录下 `models/faster-whisper-模型名` → 按模型名从缓存加载或下载。建议先用 `base` 检查流程；可试 `small` 对比准确率与资源占用。切换模型时清空旧的 `ASR_MODEL_PATH`。如需离线运行，提前备好完整模型目录并清空文字服务密钥。**本地识别不代表文字一定留在本地。**

源码版可提前下载：

```powershell
.\.venv310\Scripts\python.exe scripts\download_asr_model.py --model base
.\.venv310\Scripts\python.exe app.py --self-test-asr
```

`ASR_BEAM_SIZE` 增大通常增加计算量。`ASR_VAD_FILTER=1` 可尝试过滤静音。`PRELOAD_ASR=1` 将本地模型加载提前到启动时。`MIN_AUDIO_RMS=0.003` 是整段 WAV 的静音门槛，正常语音被判静音时先检查麦克风，再小幅调低。界面波形是自适应显示，并不改变音频。

### 小米 MiMo

```dotenv
ASR_PROVIDER=mimo
ASR_BASE_URL=https://token-plan-cn.xiaomimimo.com/v1
ASR_API_KEY=
ASR_MODEL=mimo-v2.5-asr
ASR_LANGUAGE=auto
MIMO_TEXT_MODEL=mimo-v2.6-flash
DICTATION_BUDGET_SECONDS=3
REFINE_FALLBACK_TO_RAW=1
```

这段是中国区配置示例；填自己的 Key，地址和模型可用性以个人账户为准。填写 `MIMO_TEXT_MODEL` 时，两个阶段都用小米识别地址和密钥，关闭思考，不使用单独的文字服务。只想在线识别、在本地清理文字时，清空 `MIMO_TEXT_MODEL` 和 `LLM_API_KEY`。

小米请求包含整段 Base64 音频，本程序限制编码后不超过 10,000,000 字节。长录音建议按主题分几次说。

### 兼容服务或单独文字模型

- `ASR_PROVIDER=openai` 使用兼容的 `/audio/transcriptions`。明确设置 `ASR_BASE_URL`（例如 `https://api.openai.com/v1`）、`ASR_MODEL` 和 `ASR_API_KEY`。不要把具体接口路径拼在 Base URL 后面。只有两个地址相同时才允许缺省识别 Key 并复用文字 Key。
- 小米用的是 `/chat/completions` 内的音频格式，不能只换地址而保留 `ASR_PROVIDER=openai`。
- 要单独配置文字服务，清空 `MIMO_TEXT_MODEL`，再填 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`。使用自定义服务请明确填写地址。`LLM_REASONING_EFFORT` 不支持时留空。
- `ASR_TIMEOUT_SECONDS` 管识别请求，`LLM_TIMEOUT_SECONDS` 管文字请求。普通听写在 `REFINE_FALLBACK_TO_RAW=1` 时另受 `DICTATION_BUDGET_SECONDS` 限制，超时后本地清理，不会迟到再粘贴。设为 `0` 跳过普通听写的文字模型，不会跳过在线识别。提问、编辑、翻译、历史重试和命令行文件测试不受普通听写预算限制。

### 可选 FunASR

仅源码版。建议使用独立虚拟环境，避免与 Windows 打包环境混用：

```powershell
py -3.10 -m venv .venv-funasr
.\.venv-funasr\Scripts\python.exe -m pip install -r requirements.txt -r requirements-funasr.txt
.\.venv-funasr\Scripts\python.exe -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
.\.venv-funasr\Scripts\python.exe -m pip check
.\.venv-funasr\Scripts\python.exe app.py
```

先设置 `ASR_PROVIDER=funasr`、`ASR_MODEL=paraformer-zh`，清空 `MIMO_TEXT_MODEL`。首次加载可能需要下载额外模型；默认 EXE 不含 FunASR 或 PyTorch。

## 编程输入与个人词典

在「语音输入」选择「编程需求」用于给编程助手下指令，选「口述代码」用于直接生成代码。普通听写尽量保留问题、否定、人称和数字。「跟随应用」按窗口标题匹配第一条规则，具体名称放在前面，避免 `Code` 先匹配到 `Codex`。

```dotenv
REFINE_MODE=auto
APP_PROFILE_RULES=Codex=prompt;Code=code;微信=chat;Outlook=email
REFINE_GLOSSARY_FILE=glossary.txt
SNIPPETS_FILE=snippets.txt
```

「个人词典」里每行一条，保存后下次处理生效：

```text
GitHub
Python
API
接口文档
吉特=Git
派森=Python
诶屁艾=API
```

单独的词是给文字模型的相关提示；`错词=正词` 是整段文本的直接替换，本地模式也生效。不要把常见短字或易有歧义的词设成强制替换。内联 `REFINE_GLOSSARY` 与文件合并。

`snippets.txt` 用于整句触发的快捷短语，例如：

```text
插入日报=今日完成：\n\n遇到问题：\n\n明日计划：
插入签名=谢谢。\n张三
```

说“帮我插入日报模板”会直接展开；长句中提到“日报”不会触发。快捷短语只省去文字整理，语音仍需识别。

## 快捷键与粘贴

设置里的「快捷键」用于查看，改键在 `.env`。例如用 F8 切换听写，保留 F9 退出：

```dotenv
HOTKEY_TOGGLE=f8
HOTKEY_START=
HOTKEY_STOP=
HOTKEY_EDIT_SELECTION=f7
HOTKEY_TRANSLATE=f6
HOTKEY_EXIT=f9
```

需要单独的开始、停止键时清空 `HOTKEY_TOGGLE`，分别填写 `HOTKEY_START` 和 `HOTKEY_STOP`。避免冲突；需要 AltGr 输入的键盘建议把所有右 Alt 组合改走。选区编辑依赖目标应用支持 Ctrl+C，窗口或选区变化时只预览。提问只展示答案。

- 只复制不粘贴：`COPY_AFTER_REFINE=1`、`PASTE_AFTER_REFINE=0`。
- 自动粘贴：`PASTE_AFTER_REFINE=1`，即使关闭复制也会借用剪贴板。部分应用不支持模拟粘贴。
- 从历史「重新整理」会再次处理原始文字，可能调用在线服务，不会自动覆盖当前输入框。

## 排查问题

| 现象 | 建议操作 |
| --- | --- |
| 双击后不见窗口 | 先看隐藏托盘，确认没有另一个实例。若确实退出，在原目录运行 `run_luozhi_debug.bat`，查看 `luozhi.log`。不要直接公开完整输出。 |
| 右 Alt 无反应 | 松开其他键，在记事本里单击并松开右 Alt。检查托盘菜单、快捷键设置及其他占用组合键的软件。若仍无反应，先从托盘退出，再启动 `Luozhi.exe`。 |
| 提示缺少 DLL、资源、Qt | 重新完整解压，确认 `lib` 和 `ui` 在 EXE 旁。先跑下面三项自检。 |
| 没有声音或识别为空 | 检查系统权限、选定输入设备和静音键。用短句在安静环境重试。 |
| 识别失败、密钥无效或超时 | 核对区域、地址、Key、模型权限和网络。先用本地模式排除录音问题。 |
| 一直只有基础清理 | 检查文字密钥与整理预算；超时会自动回退。历史页可比较识别和整理耗时。 |
| 结果只复制不粘贴 | 检查粘贴开关、是否换了窗口、目标是否能手动 Ctrl+V。不要在管理员窗口或密码框试。 |

在 EXE 所在目录运行；源码版把 `.\Luozhi.exe` 换成 `.\.venv310\Scripts\python.exe app.py`：

```powershell
.\Luozhi.exe --self-test-startup
.\Luozhi.exe --self-test-imports
.\Luozhi.exe --self-test-ui
```

下列命令按需选用，先准备一段可公开的 16 位 PCM WAV。在线模式可能上传文件、消耗额度。`--transcribe-file` 不粘贴，但会遵循历史和诊断开关。历史、诊断输出可能含私人内容。

```powershell
.\Luozhi.exe --self-test-asr .\sample.wav
.\Luozhi.exe --transcribe-file .\sample.wav --mode plain
.\Luozhi.exe --history 5
.\Luozhi.exe --diagnostics-last
.\Luozhi.exe --retry-last
```

`SAVE_HISTORY=1` 默认启用，`HISTORY_DAYS=0` 表示不限期。设置正天数后，在下次写入历史时清理过期记录，**不清理录音**。`SAVE_AUDIO=1` 会在 `recordings` 保存录音与诊断文本，排错后请关掉。关闭开关不会删除旧文件。
