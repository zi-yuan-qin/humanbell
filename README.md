[![HumanBell · 有些事，得你出面。](docs/assets/desktop.png)](https://github.com/zi-yuan-qin/humanbell/releases/latest)

<div align="center">

**[Windows 桌面版](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) · [安装 Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip) · [接入 MCP](#mcp) · [网页试玩](https://zi-yuan-qin.github.io/humanbell/) · [English](README.en.md)**

</div>

# HumanBell

**AI 备好提纲，叫你去谈一件事。你带回真实结果，它接着干。**

比如，你让 AI 筹办一场 30 人的分享会。它可以排议程、写主持稿、列预算。可场地方报的 1200 元含不含投影？能不能提前进场？你得跟负责人谈。

AI 调用 `humancall`，把这场洽谈交给你的桌面铃铛。你可以带着开场白和追问去现场，约到人先记一笔，谈到一半回来问 AI。等你带回“投影另收 300，提前半小时免费”，AI 才有依据把两项费用填成 1500 元，算出人均 50 元，再起草回信。

![一场洽谈中的提纲、求助、实际报价与回传](docs/assets/desktop.gif)

*动画使用真实组件的界面和模拟数据。插图中的人物与会场为虚构场景。[网页试玩](https://zi-yuan-qin.github.io/humanbell/)可试洽谈、访谈、实地彩排。演示使用本地规则，不连接模型，不会替你联系任何人。*

<a id="quickstart"></a>

## 放到电脑桌面

1. 解压 [Windows 便携包](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip)。双击 **`HumanBell.Desktop.exe`**，保留同目录的 `HumanBell.exe`。
2. 让同一台电脑、同一系统用户下的智能体连接它。解压 [Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip)，把 `humanbell` 文件夹放到 `~/.codex/skills/`，再开新会话。自定义了 `CODEX_HOME` 时用其下的 `skills`。也可以直接[配置 MCP](#mcp)。
3. 把你想做成的事情交给 AI。例如下面这个项目。

> 用 $humanbell 找出我们的新用户为什么半路放弃。你先梳理现有反馈、准备匿名访谈提纲。我去约一位愿意聊的人了解上次经历。谈完你把原话、推测和下一步验证分开，交给我一版可测试的改进方案。先不要对外发消息。

**打开铃铛，先看这次要做什么、带回什么。**「带上提纲」里可以复制全文。AI 提供了简版时，可用手机扫码带走纯文字。「写记录」里有进展、等回复、求助和交结果。前三种保持任务开放。拖入文件会填入可编辑路径，发送后才会交给智能体。

点击标题或「···」查看背景、约定产出和拒绝入口。拖动铃铛换位置，右键打开项目、历史和设置。默认静音，不抢键盘焦点。托盘可退出，无开机自启。

**如果 AI 会话已经停了**，在任务或记录里复制续接指令，粘到原对话。正在工作的智能体可以等待更新、回答求助或继续无关步骤。铃铛本身不会启动模型或唤醒已关闭的会话。

<details>
<summary>平台要求与升级</summary>

- Windows 10/11 x64，.NET Framework 4.8。便携版含引擎、二维码生成和 stdio MCP 服务，无需浏览器。程序未签名，可核对[发行页](https://github.com/zi-yuan-qin/humanbell/releases/latest)的 SHA-256 或自行构建。
- Skill 自带的命令行助手需要 Python 3.10+。macOS、Linux 和 Windows 可从源码运行 `python -m humanbell serve --open` 使用本机网页收件箱。纯对话环境也可以沿用同一份任务提纲。
- 升级前退出旧铃铛，完整解压新版本，同步更换 Skill 或重启 MCP 客户端。保留原数据目录即可读取旧记录。1.2 起 `humancall` 专用于现场工作。旧式短问题可用 `call` 或 `call_human`。
</details>

## 还有哪些事值得叫人去做？

| 项目 | AI 先做好 | 你出面 | AI 用结果继续 |
| --- | --- | --- | --- |
| 产品研究 | 研究问题、访谈提纲 | 约真实用户，听完故事再追问 | 归纳证据、整理反例、设计实验 |
| 协调交付 | 列出分歧和可选方案 | 主持讨论，了解各自能承诺的条件 | 纪要、责任清单和跟进草稿 |
| 现场活动 | 动线图、检查表 | 实地走一遍，试收音和投影 | 修改动线、制作提示牌、列备用方案 |
| 短片制作 | 分镜、台词、收音建议 | 出镜演绎，采集有授权的素材 | 剪辑、字幕和发布包 |

一个项目可以分几轮。洽谈时 AI 先写主持稿，拿到实际条件后再画座位图。需要时另发一次 HumanCall 请你去彩排。每次都交给你一件有实际结果的工作。[项目样例](skills/humanbell/references/projects.md) · [更多提纲](skills/humanbell/references/fieldwork.md)

### 用一场真实访谈跑通流程

已启动桌面铃铛或本机网页收件箱时，在源码根目录运行以下命令。需要 Python 3.10+，无需 API 密钥。

```sh
python examples/interview.py --wait 60
```

[访谈示例](examples/interview.py)会真的把访谈交到你的本机收件箱。它先生成提纲，等你出面时再准备对照问题。中途离开后，在原目录重跑同一命令即可续接。交回真实记录后，它会生成 `humanbell-interview/interview.html`。每位参与者用独立的 `--out` 目录。只记录得到同意的匿名内容。

这个示例由本地脚本处理求助、排版和回传。脚本停止时不会自动回复。接入你自己的智能体后，可以根据实际谈话内容生成针对性的建议。

<a id="agents"></a>
<a id="mcp"></a>

## 接入 MCP

在支持本机 stdio MCP 的客户端里，将命令改成你解压的位置。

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

源码安装用 `python -m pip install ".[mcp]"`，命令为该环境 Python 的绝对路径，参数为 `["-m", "humanbell", "mcp"]`。桌面组件或本机网页收件箱需单独启动。

<a id="protocol"></a>
<details>
<summary>给智能体开发者的调用约定</summary>

| 工作 | MCP | CLI |
| --- | --- | --- |
| 查看本机在线信号 | `human_ready` | `ready` |
| 交出一项真实工作 | `humancall` | `humancall` |
| 读进展或等待版本变化 | `human_status`、`wait_for_human` | `status`、`wait --after` |
| 回复当前求助 | `support_human` | `assist CALL_ID QUESTION_ID ADVICE` |
| 交回完成的成果或取消 | `return_to_human`、`cancel_call` | `finish`、`cancel` |
| 管理项目与依赖 | `start_project`、`project_status`、`record_step`、`cancel_project` | `start-project`、`project`、`record`、`cancel-project` |

```sh
python -m humanbell ready
python -m humanbell humancall "跟场地方谈周六的报价" --why "你能和负责人直接谈条件" --brief "周六下午两点到五点，30 人，能否安排？投影是否另收费？布场和超时怎么算？先不预订。" --expect "带回档期、全包价和限制。" --next "我来更新预算和回信草稿。" --pocket "30 人，周六 14–17 点。问设备、超时、布场费。" --key venue-001
python -m humanbell wait CALL_ID --after 1 --timeout 25
```

保存返回的 `id` 和 `revision`，重试使用相同 `request_key`。`waiting_external` 表示仍在等对方。`needs_help` 时读 `updates` 和 `question_id`，针对这一轮问题给建议。收到 `replied` 后读取 `human_reply`，完成承诺的工作再回传。结果和回执齐备后才解锁依赖步骤。

提纲最多 5000 字，可用 `--brief-file` 传入 UTF-8 文本。随身简版最多 320 字。一次进展最多 3000 字，交回结果最多 8000 字。默认从上次接手、进展或建议算起保留 30 天的活动窗口，`--days` 可设 1 到 365 天。详见 [CLI](skills/humanbell/references/cli.md)。
</details>

<a id="privacy"></a>

## 数据和边界

- 原生桌面组件经匿名管道连接本机引擎，不监听端口。可选网页收件箱只绑定 `127.0.0.1`，私有链接请自己保管。共享屏幕时可关闭自动展开。
- 桌面现场任务的未发送草稿用 Windows 当前用户凭据保护。已发送内容和本地 SQLite 记录是明文。同一系统用户下的进程共享数据。`python -m humanbell where` 查看位置，`HUMANBELL_HOME` 可隔离目录。已结束的请求和项目在最后更新 30 天后随使用清理。另行导出的文件由你管理。
- 随身码只编码 `HumanBell` 和提纲简版，旁人也可能读到。勿放密码、验证码、私人联系方式。共享文件路径后，已接入的智能体可能读取对应文件。它取走的内容由该客户端管理。
- 工具没有代替人填写结果的接口。人亲自沟通，智能体不会凭回复获得付款、签约、发布或联系他人的权限。

<a id="development"></a>
<details>
<summary>构建和测试</summary>

```sh
python tools/demo.py
python -m unittest discover -s tests -v
node --test tests/model.test.js
python tools/build_skill.py
```

安装 `.[mcp]` 可运行真实 stdio 测试，前端使用 Node.js 20+。`python tools/build_skill.py --install` 会保护已有同名目录。Windows 构建还需 .NET SDK 8+、.NET Framework 4.8 Developer Pack 和独立 Python 环境。

```powershell
python -m pip install "mcp>=1.12,<2" "pyinstaller>=6.11" "qrcode>=8,<9"
python tools/build_windows.py
python tools/build_desktop.py --test
python tests/desktop_frames.py dist/qa
.\dist\HumanBell.RenderTests.exe dist/qa
python tests/desktop_scenario.py dist
```

</details>

[MIT](LICENSE) · 原创三维角色、场景和程序界面。提示音由 OpenAI Sound 生成。
