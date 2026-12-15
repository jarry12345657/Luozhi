# 落纸 Luozhi

[![落纸 Luozhi：言出有声，落纸成文。Speak freely. Write beautifully.](https://cdn.jsdelivr.net/gh/jarry12345657/Luozhi@6f11717302cabd47b560717c3a85aedf71596893/docs/luozhi-brand.png)](docs/luozhi-brand.png)

落纸是 Windows 桌面语音输入工具。在记事本、聊天框或代码编辑器里点好光标，按一下**右 Alt** 开始说话，再按一下结束。落纸将录音转成文字，整理后尝试粘贴到原窗口。它不会替你按回车发送。

> 说：“嗯，你帮我看看这个接口，能不能改成分页？另外，先不要改数据库。”
>
> 听写示例：“你帮我看看这个接口，能不能改成分页？<br>
> 另外，先不要改数据库。”
>
> 想直接得到答案？不选中文字，按 **右 Alt + 空格** 开始提问。普通听写以保留原意为先，发现疑似代答会退回本地整理。模型和检测规则都可能出错，请核对后再发送。

## 从哪开始

| 你拿到的是 | 怎么运行 |
| --- | --- |
| 含 `Luozhi.exe`、`lib`、`ui` 的 Windows 分发包 | 完整解压到自己可写的文件夹，按下面的方式选配置，再双击 `Luozhi.exe`。不必安装 Python。 |
| GitHub 的 **Code → Download ZIP**，或者 `git clone` | 这是源码，没有 EXE、模型权重和私人密钥。先按[源码运行](#源码运行)安装依赖。 |

建议使用 Windows 10/11 x64、带麦克风的电脑。先允许桌面应用访问麦克风，退出其他占用右 Alt 的听写软件。升级时请先退出旧版，再将私人配置、词典和历史迁入新目录。详见[升级说明](docs/usage.md#配置与升级)。

### 选择一种配置

配置与 `app.py` 或 `Luozhi.exe` 放在同一目录。下面命令在该目录的 PowerShell 中运行，**二选一**；已有 `.env` 时直接编辑。也可用资源管理器复制并改名，注意不要保存成 `.env.txt`。

**A. 不用密钥，先在本地试一试。** 默认使用 CPU 上的 Whisper base。没有模型时第一次使用需要联网下载；模型就绪后不需要在线语音或文字服务。默认仅做基础清理和词典替换，不提供模型问答、翻译或改写。

```powershell
Copy-Item .env.example .env
```

**B. 用自己的小米 MiMo Token Plan。** 录音和文字会发往配置的服务，可能占用额度。按自己的订阅核对 `ASR_BASE_URL` 和模型权限，再在本地填写 `ASR_API_KEY`。模板已设置识别和文字整理共用该密钥。

```powershell
Copy-Item env.mimo-token-plan.example .env
notepad .env
```

其他兼容接口、FunASR、离线模型路径和术语设置见[使用手册](docs/usage.md)。在线识别必须显式填写 `ASR_BASE_URL`，不会自动借用文字服务地址。

### 源码运行

以下命令使用 Python 3.10 x64，包含 pip、venv 和 Tk。已下载源码 ZIP 的用户在解压后的项目目录打开 PowerShell，跳过前两行。

```powershell
git clone https://github.com/jarry12345657/Luozhi.git
cd Luozhi
py -3.10 -m venv .venv310
.\.venv310\Scripts\python.exe -m pip install -r requirements.txt
```

选好上面的一种配置后运行：

```powershell
.\.venv310\Scripts\python.exe app.py
```

### 第一次听写

1. 在 Windows 通知区域找带红点的墨绿色声波图标，可能藏在向上的小箭头里。**待机时没有悬浮条**。左键打开设置，右键打开菜单。
2. 点「麦克风试音」，确认波形随声音变化。选错设备可切换，停止试音后点「保存设置」。
3. 在记事本点入空白处，按右 Alt，说“一会儿把文档发给我”，再按右 Alt。等待识别与整理结束。窗口切换时通常只复制，回到输入框按 `Ctrl+V` 即可。
4. 右键托盘图标打开「历史记录」，对照原始识别和整理结果。历史默认保存在本机；可在设置中关闭或设保留天数。录音默认不保存。

| 默认按键 | 作用 |
| --- | --- |
| 右 Alt | 点按一次开始，再点按一次完成。无需长按 |
| 右 Alt + 空格 | 无选区提问；有选区则提问或改写。松开组合键开始，右 Alt 完成 |
| 右 Alt + 右 Shift | 翻译，默认目标是英语。右 Alt 完成 |
| Esc | 录音中取消，本次不提交识别 |
| F9 | 退出程序，也可用托盘菜单 |

自动粘贴通过剪贴板和 `Ctrl+V` 实现，不能确认第三方软件实际接收。不要在密码框、敏感文档或会直接执行多行命令的终端试用。

## 继续阅读

- [日常使用、模型、快捷键、排错](docs/usage.md) · [隐私与反馈](SECURITY.md)
- [功能与验收](https://github.com/jarry12345657/Luozhi/blob/main/docs/requirements.md) · [开发、测试和打包](https://github.com/jarry12345657/Luozhi/blob/main/docs/development.md)
- [产品介绍 HTML](https://github.com/jarry12345657/Luozhi/blob/main/docs/luozhi-product-brief.html)：在源码目录中用浏览器打开，保留 `docs`、`ui` 的相对位置。页面中的旧版样例耗时不代表当前速度。
