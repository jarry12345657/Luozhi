<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/jarry12345657/Luozhi@13545d34200078e5df14d4449f7c4b5b4c44820e/docs/presentation-assets/luozhi-dictation.gif" width="100%" alt="落纸 Luozhi · 言出有声，落纸成文。听写悬浮条依次显示录音波形、语音识别、纠错与分段、已发送粘贴。">
</p>

<p align="center">
  <strong>落纸 Luozhi · Windows 语音输入</strong><br>
  把你说的话写进正在用的编辑器、聊天框或文档。
</p>

<p align="center">
  <a href="#特色功能">特色功能</a> ·
  <a href="#界面预览">界面预览</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#默认快捷键">快捷键</a> ·
  <a href="docs/usage.md">使用手册</a> ·
  <a href="SECURITY.md">数据与隐私</a>
</p>

把光标放在输入框，点一下 <kbd>右 Alt</kbd> 开始说话，再点一下结束。落纸会在录音结束后识别语音，整理文字并尝试粘贴到原窗口。**只粘贴，不按回车发送。**

## 特色功能

### 把问题写下来，还是让模型回答？

给编程助手提需求时，常常边想边说，中途改口，最后再补一句限制。开启文字整理后，落纸会尝试去掉口头停顿、纠正错词、补齐标点，按意思分段。

> **你说**<br>
> 嗯，帮我看一下那个订单接口，为什么会请求两次？然后超时先设成五秒，呃不对，三秒。还有就是，先别改数据库。

> **整理后**<br>
> 帮我看一下订单接口，为什么会请求两次？
>
> 超时先设成 3 秒。先别改数据库。

- **想把问题发给别人？** 用普通听写，保留“为什么”和“先别改”。检测到模型可能在替你回答或追加建议时，落纸会退回本地清理后的原文。
- **想让落纸来回答？** 不选中文字，按 <kbd>右 Alt</kbd> + <kbd>空格</kbd> 提问。答案单独展示，不写进输入框。

*以上是开启文字模型后的效果示例。不同模型的处理会有差异，发送前请核对数字、人名和关键约束。*

### 给编程助手提需求，或直接口述代码

在「语音输入 → 输出风格」里选择你要写的内容，也可以按应用窗口标题自动切换。

**编程需求** · 说“给登录接口补两个测试，密码错误和账号锁定，先别动实现”，整理成可以直接发给编程助手的任务：

> 请为登录接口补充两项测试：密码错误、账号锁定。先不要修改实现。

**口述代码** · 说“用 Python 定义一个函数 add，参数 a 和 b，返回 a 加 b”，可以得到：

```python
def add(a, b):
    return a + b
```

落纸只输出文本，不会运行代码。想让别人帮忙时，说“帮我看看这个函数怎么改”仍应保留为请求。

### 选区改写、消息整理与语音翻译

| 你想做什么 | 说给落纸听 | 输出示例 |
| --- | --- | --- |
| 改写选中的文字 | 选中“这个今天搞不完”，按右 Alt + 空格，说“改成正式一点，明早十点前交付” | 今天暂时无法完成，预计明早 10 点前交付。 |
| 整理工作消息 | 嗯，接口已经修好了，那个，麻烦你再试一下 | 接口已经修好了，麻烦你再试一下。 |
| 说中文，写英文 | 按右 Alt + 右 Shift，说“这次提交只更新文档，不修改代码” | This commit updates the documentation only. No code changes. |

以上语义整理、生成代码、选区编辑、问答和翻译需要文字模型。只用本地 Whisper 时，也可以用下面的词典替换和快捷短语。

### 记住专业术语，复用常写的内容

- **个人词典** · 填入 `派森=Python`、`吉特=Git`，每行一条。保存后下次听写生效，本地模式也能替换。只写 `GitHub` 这样的单词，则作为文字模型的术语提示。
- **快捷短语** · 把重复输入的日报、签名或代码审查清单写成模板。整句说“插入日报”就能展开，讨论“日报模板怎么改”时不会误插入。
- **跟随应用** · 可以让编程助手收到分点需求，让聊天软件保留口语，让邮件客户端采用正式表达。窗口标题按填写顺序匹配，具体名称排在前面。

<details>
<summary><strong>展开配置示例：让 Codex、微信和 Outlook 使用不同风格</strong></summary>

在程序目录的 `.env` 中设置，修改后重启：

```dotenv
REFINE_MODE=auto
APP_PROFILE_RULES=Codex=prompt;Code=code;微信=chat;Outlook=email
REFINE_GLOSSARY_FILE=glossary.txt
SNIPPETS_FILE=snippets.txt
```

在同目录的 `snippets.txt` 中添加一行：

```text
插入日报=今日完成：\n\n遇到问题：\n\n明日计划：
```

说“插入日报”会生成三段空白提纲。模板在本机展开，语音是否上传仍由识别配置决定。

</details>

### 实时波形、粘贴保护与历史重试

| 场景 | 落纸怎么处理 |
| --- | --- |
| 不确定有没有录到 | 待机时只留托盘图标。开始录音后，悬浮条显示实时音量和时长；结束后依次显示识别、整理和输出状态。 |
| 说完切到了别的窗口 | 写入剪贴板前后核对原窗口。发现窗口变化时默认只复制，回去按 <kbd>Ctrl</kbd> + <kbd>V</kbd> 即可。 |
| 要求改写一段选中的文字 | 只有识别到明确的改写指令、原窗口和选区仍匹配时才尝试替换。提问或选区变化时只预览。 |
| 文字模型迟迟不返回 | 普通听写默认给文字整理 **3 秒**，不含录音和识别。超时先交付本地清理稿，迟到的结果不会再粘贴一次。 |
| 结果里有个词不对 | 从历史里对照原始识别与整理结果，分别查看耗时。修正词典后可以重新整理，不必再说一次，重试结果仅预览。 |

## 界面预览

| 麦克风试音与输入设置 | 原始识别与整理结果 |
| :---: | :---: |
| [![语音输入：设备、实时音量、输出风格、隐私与粘贴开关](https://cdn.jsdelivr.net/gh/jarry12345657/Luozhi@13545d34200078e5df14d4449f7c4b5b4c44820e/docs/presentation-assets/luozhi-input.png)](https://cdn.jsdelivr.net/gh/jarry12345657/Luozhi@13545d34200078e5df14d4449f7c4b5b4c44820e/docs/presentation-assets/luozhi-input.png) | [![历史记录：原文和整理结果对照、处理耗时、重新整理与复制](https://cdn.jsdelivr.net/gh/jarry12345657/Luozhi@13545d34200078e5df14d4449f7c4b5b4c44820e/docs/presentation-assets/luozhi-history.png)](https://cdn.jsdelivr.net/gh/jarry12345657/Luozhi@13545d34200078e5df14d4449f7c4b5b4c44820e/docs/presentation-assets/luozhi-history.png) |

点击图片查看大图。画面由桌面端预览模式生成，文字、波形和用时均为演示数据。源码用户可运行 `preview_ui.py` 查看完整界面，无需录音或 API Key。

## 快速开始

**环境：** Windows 10 / 11 x64、可用的麦克风。先允许桌面应用访问麦克风，退出占用右 Alt 的其他语音工具。已有旧版请先看[升级说明](docs/usage.md#配置与升级)。

### 1. 准备程序

**从 GitHub 获取源码** · [下载源码 ZIP](https://github.com/jarry12345657/Luozhi/archive/refs/heads/main.zip) 或用 Git 克隆。源码不含 EXE、模型权重和私人密钥。安装 Python 3.10 x64（含 pip、venv 和 Tk），在 PowerShell 中运行：

```powershell
git clone https://github.com/jarry12345657/Luozhi.git
cd Luozhi
py -3.10 -m venv .venv310
.\.venv310\Scripts\python.exe -m pip install -r requirements.txt
```

已下载源码 ZIP？在解压后的项目根目录打开 PowerShell，跳过前两行。

**已拿到 Windows 分发包** · 如果压缩包内有 `Luozhi.exe`、`lib` 和 `ui`，完整解压到可写目录，不需要安装 Python。不要只复制 EXE。自行打包见[构建指南](https://github.com/jarry12345657/Luozhi/blob/main/docs/development.md#构建-windows-目录)。

### 2. 选择语音和文字服务

下面两个模板任选其一。在 `app.py` 或 `Luozhi.exe` 所在目录打开 PowerShell。**已有 `.env` 时直接编辑，不要用模板覆盖。**

| | 本地 Whisper | 小米 MiMo Token Plan |
| --- | --- | --- |
| 适合 | 先试用、离线听写、保留音频在本机 | 中文夹英文、语义分段、改写、问答与翻译 |
| 语音识别 | `faster-whisper` 的 `base` 模型，默认 CPU | `mimo-v2.5-asr` |
| 文字处理 | 基础清理、词典替换、模板展开 | `mimo-v2.6-flash`，与识别共用密钥 |
| 需要准备 | 无需密钥；没有权重时首次下载需要联网 | 自己的密钥和可用额度，核对订阅区域、地址与模型权限 |

**本地使用**

```powershell
Copy-Item .env.example .env
```

**使用小米 MiMo**

```powershell
Copy-Item env.mimo-token-plan.example .env
notepad .env
```

填入 `ASR_API_KEY`，确认 `ASR_BASE_URL` 与账户区域匹配后保存。在线识别会上传录音，在线文字处理会发送转写和相关术语，选区编辑还会发送选中的文字。

也可以选用 [FunASR（仅源码版）或其他兼容服务](docs/usage.md#选择语音和文字模型)，或把语音识别与文字整理交给不同服务。若需完全离线，请备好本地模型，选择本地识别并清空 `MIMO_TEXT_MODEL`、`LLM_API_KEY`。

### 3. 在记事本里试一句

源码版运行以下命令；分发版双击 `Luozhi.exe`。

```powershell
.\.venv310\Scripts\python.exe app.py
```

1. 在 Windows 通知区域找到带红点的绿色声波图标。左键打开「语音输入」，点「麦克风试音」检查波形，停止试音后保存设置。
2. 点进记事本，轻按并松开 <kbd>右 Alt</kbd>，说“明天下午三点开会，记得带上接口文档”，再点一次结束。无需长按。
3. 等文字出现。右键托盘图标打开「历史记录」，可以对照识别原文和整理结果。

## 默认快捷键

| 操作 | 按键 | 结果 |
| --- | --- | --- |
| 听写 | <kbd>右 Alt</kbd> | 点按开始，再点按完成 |
| 提问 | <kbd>右 Alt</kbd> + <kbd>空格</kbd> | 不选中文字时开始提问，答案单独展示 |
| 处理选区 | 选中文字后按 <kbd>右 Alt</kbd> + <kbd>空格</kbd> | 说“压缩到两句话”或“解释这段话” |
| 翻译 | <kbd>右 Alt</kbd> + <kbd>右 Shift</kbd> | 默认译成英语，可在设置中更改 |
| 放弃本次录音 | <kbd>Esc</kbd> | 录音中取消，不提交识别 |
| 退出 | <kbd>F9</kbd> | 也可从托盘菜单退出 |

组合键全部松开后开始录音，统一用右 Alt 完成。[修改热键与粘贴行为](docs/usage.md#快捷键与粘贴)

## 数据与隐私

- **历史和录音是两个开关。** 历史默认保存在本机，可能包含窗口标题、选区和正文。录音默认不保存。关闭开关不会删除已有文件。
- **自动粘贴使用系统剪贴板。** 程序无法确认其他应用是否接收了粘贴。同一窗口里移动光标或切换标签页不一定能被识别。不要在密码框或会直接执行命令的终端中试用。
- **密钥只放在本机。** 不要分享用过的程序目录。提交问题时请用虚构示例替代真实录音、历史和配置信息。

[隐私与反馈](SECURITY.md) · [常见问题](docs/usage.md#排查问题) · [功能验收](https://github.com/jarry12345657/Luozhi/blob/main/docs/requirements.md) · [开发与测试](https://github.com/jarry12345657/Luozhi/blob/main/docs/development.md)

<details>
<summary><strong>对外介绍与演示</strong></summary>

下载并解压源码，在浏览器中打开 [docs/luozhi-product-brief.html](https://github.com/jarry12345657/Luozhi/blob/main/docs/luozhi-product-brief.html)，保留 `docs` 和 `ui` 的相对位置。页面包含听写演示、同一段音频的识别对比、技术架构和三分钟宣讲提纲。旧版样例耗时不代表当前速度。

</details>
