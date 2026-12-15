# 落纸开发指南

[快速开始](../README.md) · [验收场景](requirements.md) · [隐私边界](../SECURITY.md)

## 代码地图

| 文件 | 职责 | 修改后的重点检查 |
| --- | --- | --- |
| `app.py` | 读取配置、录音、识别、文字整理、输出、历史及 CLI | 是否会错发、重复写入、泄露选区或丢掉原文 |
| `shortcuts.py` | 全局按键注册、右 Alt 组合键状态机 | 按住重复、逆序松开、Esc 放弃、卸载钩子 |
| `qt_ui.py`、`ui/Panel.qml`、`ui/Bar.qml` | 设置、词典、历史、语音悬浮条 | 仅在 GUI 线程改控件；试音、隐藏、切页时关闭设备 |
| `desktop_ui.py` | 共享托盘、音量算法、Tk 备用界面 | 备用入口、默认隐藏、麦克风释放 |
| `brand.py`、`ui/` | 品牌常量、图标和图片 | `luozhi.svg` 用于面板；小尺寸图标高对比；`ui/icons/LICENSE` 随图标分发 |
| `preview_ui.py` | 假数据界面预览和截图 | 不读用户历史、不录音、不调用模型 |
| `scripts/` | 下载 Whisper 权重、按阶段跑 WAV 基准 | 报告含文本和路径，放在 `artifacts/`，不要提交 |
| `build_cxfreeze.ps1`、`setup_cxfreeze.py` | 独立构建环境和资源清单 | 核对指定模型、模板、Qt 资源和隐私文件 |

程序使用 `Luozhi.exe`、`luozhi.log` 和独立的 Windows 互斥量。升级前先退出旧版，避免两代程序同时监听热键。用 `app_base_dir()` 解析运行目录，不依赖启动时的工作目录。

## 数据流与线程

```mermaid
flowchart TD
  A[快捷键或悬浮条] --> B[命令队列]
  B --> C[录音与处理工作线程]
  C --> D{取消还是停止}
  D -->|取消| E[关闭流并清空录音]
  D -->|停止| F[临时 WAV 与音量检查]
  F --> G[本地或在线识别]
  G --> H{有效识别}
  H -->|否| I[提示并清理]
  H -->|是| J[按模式整理或展开模板]
  J --> K{是否允许写回}
  K -->|提问或选区不匹配| L[仅预览]
  K -->|普通听写或明确改写| M[复核窗口后发送粘贴或只复制]
  L --> N[按配置保存历史和诊断]
  M --> N
  N --> O[移除临时 WAV]
```

- `AltGestures` 按物理键位匹配按下和释放，避免 Shift 改变字符名造成残留。开始新一轮右 Alt 操作时只复核上次残留的键；全部松开才派发组合键命令。钩子和音频回调不能等待网络；`Recorder` 回调复制音频帧并限频发布电平。
- `run_hotkey_loop` 中的工作线程串行处理录音、识别、写回及历史重试。桌面层通过队列接收状态；Qt 定时器驱动显示，不由工作线程直接修改 QML。
- `Config` 是不可变快照。`save_preferences` 只替换指定配置项，保留其他行；同目录临时文件写完后原子替换。`.env`、历史和词库是用户数据，不能从构建目录覆盖。
- `transcribe` 路由本地 Whisper、FunASR、兼容转写或 MiMo 音频请求。在线识别必须有显式地址；不允许地址缺失时向独立文字服务发送音频。异常对象不能转成字符串粘贴。
- `interactive_refine` 限制普通听写等待时间。`within_budget` 只限制等待，不保证取消已经发送的 HTTP 请求。后台迟到任务没有写入剪贴板和历史的权限。问答、编辑、翻译失败时不能粘贴原始指令。
- `refine_text` 把普通听写作为数据交给模型。`looks_like_reply` 对比人称、问题、增删内容；异常则使用 `local_cleanup`。这不是语义等价证明。修改阈值时同时测试误放行和误拦截。
- `process_audio` 在输出前判断是否只预览，选区改写必须有明确 `EDIT:` 标识；`emit_text` 在写剪贴板前后检查原窗口句柄。不能防止同一窗口内光标移动，也无法确认第三方应用是否接收。
- `read_history_entries` 跳过损坏记录。界面只保留最近 100 条有效记录，仍要扫描文件；启用保留天数时在新增记录前清理过期数据。不要把历史内容写入错误日志。

## 本地验证

按 README 创建 Python 3.10 x64 环境。以下命令在项目根目录运行，测试需要 Windows 桌面及 Tk/Qt。测试使用替代对象模拟 API、按键与写回，不要求真实密钥。

```powershell
$python = ".\.venv310\Scripts\python.exe"
& $python -m pip check
& $python -m unittest discover -s tests
& $python -m compileall -q app.py brand.py desktop_ui.py qt_ui.py shortcuts.py preview_ui.py setup_cxfreeze.py scripts tests
& $python app.py --self-test-startup
& $python app.py --self-test-imports
& $python app.py --self-test-ui
```

从托盘退出正在使用的实例，再手工验收组合键与真实输入框。自检命令本身不注册常驻热键。预览用 `python preview_ui.py`；无窗口生成示例界面：

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QUICK_BACKEND = 'software'
& $python preview_ui.py --render artifacts/luozhi
Remove-Item Env:QT_QPA_PLATFORM,Env:QT_QUICK_BACKEND
```

用非敏感 16 位 PCM WAV 回归识别和整理。命令行文件处理不自动粘贴，但遵守本地历史和诊断设置；在线模式可能上传录音或文字。基准脚本不调用粘贴，直接调用 `refine_text`，不包含桌面 3 秒预算。字错率只比较普通转写，不用于生成的代码或翻译。

```powershell
& $python app.py --transcribe-file .\sample.wav --mode plain
& $python scripts\benchmark_pipeline.py --case ".\sample.wav|这是参考原文" --json artifacts\benchmark.json
```

## 构建 Windows 目录

在装有 Python 3.10 x64 的 Windows 机器上运行。默认会创建单独的 `.venv-build`，安装运行和构建依赖，并下载 base。不要在带 FunASR、Torch 或私人插件的日常环境中打包。

```powershell
$python = py -3.10 -c "import sys; print(sys.executable)"
.\build_cxfreeze.ps1 -PythonExe $python -Model base
```

下载脚本使用 Systran 的模型名（例如 `base`、`small`）。已备好模型时可使用 `-SkipModelDownload`。它不等于“禁用模型”：若模型目录存在，打包指定模型；没有目录时不附带权重。需要离线使用时务必确认目录存在并通过下面的离线自检。非 base 模型还需在使用时把 `ASR_MODEL` 改成相同名称。脚本不改系统代理或镜像地址。

输出在 `artifacts\release-时间戳\luozhi\`。在新生成的目录运行：

```powershell
.\Luozhi.exe --self-test-startup
.\Luozhi.exe --self-test-imports
.\Luozhi.exe --self-test-ui
.\Luozhi.exe --self-test-asr
```

最后一条在本地模式加载模型，未预置可能下载；在线模式需另给 `.\sample.wav`。打包后的测试会产生日志，请使用测试副本。发布前核对：

1. 只分享新的完整构建目录，保留 `lib`、`ui`、文档和三个无密钥示例。模型仅保留指定权重、词表、配置。不要压缩个人安装目录。
2. 核对 `git status --short`、`git diff --cached --check`、`git diff --cached --stat` 及待发布文件清单，排除密钥、测试音频、历史、个人配置和调试输出。
3. 打包机器验证不能替代另一台 Windows 机器实测。按[验收表](requirements.md)检查麦克风、输入法、窗口切换与自动粘贴，注明未验证环境。
