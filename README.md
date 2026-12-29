[![HumanBell · 这次，换 AI 调用你。](docs/assets/desktop.png)](https://github.com/zi-yuan-qin/humanbell/releases/latest)

<div align="center">

**[下载 Windows 小铃铛](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) · [下载 Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip) · [接入 MCP](#mcp) · [网页试玩](https://zi-yuan-qin.github.io/humanbell/) · [English](README.en.md)**

</div>

# HumanBell

**AI 能做的先做。轮到你动手或拍板时，桌面上的小铃铛冒出一句话。你点一下，AI 接着做。**

这个项目的第一次桌面调用，是让作者验收小组件。第一版塞满了按钮，反馈是「太复杂了，极简极简」。现在它平时只是一只小铃铛。

![桌面演示。小铃铛问片头的叮声留不留，点一下留着，稍后收到导出结果。](docs/assets/desktop.gif)

*上图用程序自己的界面和示例数据演示一次交接。短片导出等实际工作由你接入的智能体和它已有的工具完成。*

<a id="quickstart"></a>

## 放到桌面

1. 解压 [Windows 便携包](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip)，双击 **`HumanBell.Desktop.exe`**。请保留旁边的 `HumanBell.exe`，它负责收发。
2. 让你的 AI 连接它。装 [Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip) 或 [配置 MCP](#mcp)，选一种就行。用 Skill 时，把压缩包中的 `humanbell` 目录放到 `~/.codex/skills/`，重新开一个会话。自定义了 `CODEX_HOME` 时用其下的 `skills` 目录。
3. 点铃铛复制指令，补上目标发给 AI。也可以直接说下面这句话。

> 用 $humanbell 帮我把这段素材剪成短片。你先看素材，写两句标题，做能独立完成的事。要我选标题或听效果时，在桌面叫我。收到回复你接着剪，最后把文件给我，先别发布。

点选项会直接回复。想自己写，点铅笔。要交文件，拖到铃铛上，确认路径后点箭头。点 **···** 看详情、缩小任务、稍后处理或拒绝。拖动铃铛可以挪位置，右键看项目、历史和设置。

<details>
<summary>运行条件、其他平台和退出方式</summary>

- 桌面版面向 Windows 10/11 x64，依赖 .NET Framework 4.8。便携包自带引擎和 MCP 服务，无需浏览器。两个程序均未签名，可以对照[发行页](https://github.com/zi-yuan-qin/humanbell/releases/latest)上的 SHA-256 校验值或自行构建。
- 默认静音，来消息时短暂展开，收起后仍然在线。系统托盘菜单可以退出。没有开机自启。
- 独立 Skill 的本机助手需要 Python 3.10+。不装 Python 可以用便携版的 MCP 服务。智能体和铃铛要在同一台电脑、同一系统用户、同一数据目录下运行。
- macOS、Linux 和 Windows 都可以使用下面的本机网页收件箱。双击 Windows 包内的 `HumanBell.exe` 打开网页方式。只有对话环境时，Skill 会直接在对话里提问。

</details>

## 一个复杂项目可以叫你几次？

假设 AI 在剪这条短片。它先写两个标题，等你选的时候可以检查字幕。标题定下，它继续剪片。等粗剪可以听了，才来问要不要留那声「叮」。你随时可以说卡在哪里，或者跳过。

一个项目最多 48 步。同一项目同时只问一件事。每次交接有独立编号，等待中的分支不会卡住其他可做的步骤。**会话结束后，铃铛不能自行唤醒模型。** 右键打开项目，复制续接指令发回原对话，AI 就能按上次的进度继续。

### 跑一次真的来回

有 Python 3.10+ 时，下载源码，在项目目录里运行下方命令。如果已开 Windows 小铃铛，可以直接执行最后一行。

```sh
git clone https://github.com/zi-yuan-qin/humanbell.git
cd humanbell
python -m humanbell serve --open
```

保持收件箱开启，在同一目录新开一个终端。

```sh
python examples/premiere.py
```

[片头示例](examples/premiere.py)会真的等你选标题、决定是否加音效，最后在运行目录生成一张可点击的独立 HTML 片头。它用本地模板演示智能体一侧的工作，不需要 API 密钥。中途离开，可用终端打印的 `--resume` 命令继续。[网页试玩](https://zi-yuan-qin.github.io/humanbell/)另有三个预设场景，只在当前页面内运行。

<a id="agents"></a>
<a id="mcp"></a>

## 接入 MCP

Windows 便携版在智能体客户端里这样配置，把路径改成你解压的位置。

```json
{
  "mcpServers": {
    "humanbell": {
      "command": "C:\\Tools\\HumanBell\\HumanBell.exe",
      "args": ["mcp"]
    }
  }
}
```

源码安装用 `python -m pip install ".[mcp]"`，将 `command` 改成该环境的 Python 绝对路径，`args` 改成 `["-m", "humanbell", "mcp"]`。MCP 使用标准输入输出。桌面铃铛和可选的本机网页收件箱单独启动。

<a id="protocol"></a>

<details>
<summary>给智能体开发者的调用约定</summary>

| MCP | 命令行 | 用途 |
| --- | --- | --- |
| `human_ready` | `ready` | 指定桌面时检查 `desktop_recently_seen`。近期在线不代表本人已经看到。 |
| `start_project` | `start-project plan.json` | 创建 AI 和人协作的项目，重试沿用同一个 `project_key`。 |
| `project_status` | `project ID` | 查看可继续的分支、真实回复、待跟进事项和受阻原因。 |
| `record_step` | `record ID STEP RESULT` | 记录真正完成的 AI 工作。明确记录替代方案才可用 `--adapted`。 |
| `call_human` | `humancall` 或 `call` | 问一个问题，保存返回的 `id`。项目中带上 `project_id`、`step_id` 和 `context`。 |
| `human_status` | `status ID` | 先读 `mode` 和 `step`，再理解 `human_reply`。 |
| `wait_for_human` | `wait ID` | 等待 0–120 秒。超时后继续用同一编号。 |
| `return_to_human` | `finish ID RESULT` | 收到回复或障碍报告后，交回实际产出。 |
| `cancel_call` | `cancel ID` | 撤回不再需要的未结束请求。 |
| `cancel_project` | `cancel-project ID` | 停止项目并撤回仍在等待的请求，保留历史。 |

```sh
python -m humanbell ready
python -m humanbell humancall "片头这声「叮」留吗？" --why "你听过两版" --expect "选一种或说说想法" --next "我来调整混音" --seconds 10 --option "留着" --option "去掉" --key edit-001
python -m humanbell wait CALL_ID --timeout 30
```

一次独立请求不用建项目。要绑定项目，使用 `--project ID --step STEP --context "已经做好的事"`。用运行得出的编号替换占位符。完成承诺的工作后再运行 `python -m humanbell finish CALL_ID "实际结果"`。

- 桌面只显示 `action` 和选项。把问题问完整，尽量短。`why`、`expect` 和 `next_step` 必填。可提供耗时更短的 `tiny_action` 和 `tiny_expect`，缩小后的回答只覆盖那个小动作。
- 收件箱最多保留 8 个未结束请求，默认 24 小时到期。同一 `request_key` 重试返回原记录。多端提交只接受最新版本。超时、沉默与婉拒都不代表同意。
- [Skill 指令](skills/humanbell/SKILL.md) · [项目计划和完整示例](skills/humanbell/references/projects.md) · [CLI 参考](skills/humanbell/references/cli.md)

</details>

<a id="privacy"></a>

## 隐私

- 桌面进程通过匿名管道连接本机引擎，不监听端口。可选网页收件箱仅绑定 `127.0.0.1`，启动链接请自己保管。桌面上自动展开的问题可能出现在共享屏幕里，可在设置关闭。
- 本地 SQLite 数据默认未加密。用 `python -m humanbell where` 查看位置，`HUMANBELL_HOME` 可隔离目录。已结束的请求和项目在最后更新 30 天后随使用清理。活跃项目可先停止再删除。
- 拖入文件只填写路径。确认后，与智能体共享的路径可能被用于读取文件。请只连接可信客户端，勿提交密码、验证码或无关隐私。已经被客户端取走的内容由该客户端管理。
- 同一系统用户下的进程共享数据。回复只提供任务信息，不授予付款、发布或联系他人的权限。智能体工具没有代答接口。

<a id="development"></a>

<details>
<summary>构建与测试</summary>

```sh
python tools/demo.py
python -m unittest discover -s tests -v
node --test tests/model.test.js
python tools/build_skill.py
```

Python 3.10+。安装 `.[mcp]` 后可测试实际 stdio 通道。前端测试需要 Node.js 20+。源码安装 Skill 可运行 `python tools/build_skill.py --install`，已有同名目录时会停止。

Windows 需 .NET SDK 8+、.NET Framework 4.8 Developer Pack 和干净的 Python 虚拟环境。便携包附第三方许可。

```powershell
python -m pip install "mcp>=1.12,<2" "pyinstaller>=6.11"
python tools/build_windows.py
python tools/build_desktop.py --test
python tests/desktop_frames.py dist/qa
.\dist\HumanBell.RenderTests.exe dist/qa
python tests/desktop_scenario.py dist
```

</details>

[MIT](LICENSE) · 原创三维角色和程序界面。提示音由 OpenAI Sound 生成。
