[![HumanBell · 轮到你，就叮一下。你做一小步，AI 接着干。](docs/assets/hero.png)](https://zi-yuan-qin.github.io/humanbell/)

<div align="center">

**[立即试玩](https://zi-yuan-qin.github.io/humanbell/) · [下载 Windows 版](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) · [下载独立 Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip) · [English](README.en.md)**

[第一次使用](#quickstart) · [接入智能体](#agents) · [工具约定](#protocol) · [隐私和边界](#privacy) · [开发与测试](#development)

</div>

# HumanBell

**让 AI 在需要你时，调用一次 `call_human()`。**

你想卖掉一盏旧台灯。AI 能把转卖文案写好，可它够不着开关。

它请你花 30 秒试试有几种光色。今天没劲？点 **缩成 5 秒**，只按一下开关。回一句「亮了，暖黄光」，剩下的交给它。它会知道你只试了一次，其他档位仍然未知。

[![接力示例。AI 提出请求，你选一个更小的动作，AI 拿到实际观察后交回草稿。](docs/assets/humanbell.gif)](https://zi-yuan-qin.github.io/humanbell/)

每次只看一件事。可以直接回答、先动手、缩小、晚点再来、告诉 AI 卡在哪里，或者拒绝。计时结束不会把事情标成失败，沉默也不算答应。

<a id="quickstart"></a>

## 第一次使用

| 你想做什么 | 从这里开始 |
| --- | --- |
| 先体验一次 | [点开演示](https://zi-yuan-qin.github.io/humanbell/)，选「缩成 5 秒」→「模拟开灯」→「交给 AI」。也可以试试「没亮」。三组场景均在页面内按预设规则反馈，无需登录。 |
| 直接在对话里用 | 下载 [Skill 压缩包](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip)，把其中的 `humanbell` 文件夹解压到 `~/.codex/skills/`，重新开一个会话。若自定义了 `CODEX_HOME`，用它下面的 `skills` 目录。 |
| 想收到任务卡和提示音 | 打开下方的本机收件箱，保留启动窗口和页面。在本机用同一个系统用户运行 Skill 或 MCP 服务。需要提醒时再点「开启提醒」。 |
| 已有支持 MCP 的客户端 | [连接本机 stdio 服务](#agents)，让你的智能体使用六个工具。 |

安装好 Skill 后，试着发这句话。

> 用 $humanbell 帮我给一件闲置物品写转卖文案。你先写能写的，需要我时只叫我做一个小动作。如果我嫌麻烦，再给我一个五秒版。收到我的回复你接着写，先别发布。

**Windows 用户**可以直接解压 [便携版](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip)，双击 `HumanBell.exe`。应用自带 Python 运行时和 MCP 服务。程序未做代码签名，发行页提供 SHA-256 校验值和可审阅的源码。

**从源码运行**需要 Python 3.10 或更高版本。收件箱和命令行只用标准库。

```sh
git clone https://github.com/zi-yuan-qin/humanbell.git
cd humanbell
python -m humanbell serve --open
```

若你的命令是 `python3`，将示例中的 `python` 换成 `python3`。去掉 `--open` 会只打印本机专用链接。按 Ctrl+C 停止收件箱。

在同一台电脑的另一个终端，进入同一个源码目录，跑一次真正的请求和回复。

```sh
python examples/lamp.py
```

这段小程序会把请求写入本机收件箱，等待你的实际回复，再按模板生成文案。它不访问模型。没看到任务卡时，先检查本机收件箱是否还开着，以及两个进程是否用了同一个 `HUMANBELL_HOME`。

<a id="agents"></a>

## 接入你的智能体

### Agent Skill

从源码安装也只要一条命令。已有同名目录时会停止，不会覆盖你的改动。

```sh
python tools/build_skill.py --install
```

[阅读 Skill 指令](skills/humanbell/SKILL.md)。没有收件箱时，Skill 会把这一步留在对话中。打开收件箱后，附带的 Python 助手能直接收发任务卡。单独使用独立 Skill 的本机助手需要 Python 3.10+。若电脑上没有 Python，可用下面的 Windows MCP 方式。

### MCP

从源码目录运行以下命令，安装可选的 [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)。

```sh
python -m pip install ".[mcp]"
python -c "import sys; print(sys.executable)"
```

将下列配置中的 `command` 换成上一步打印的绝对路径。在 Windows 便携版里，直接填 `HumanBell.exe` 的绝对路径，并把 `args` 改成 `["mcp"]`。

```json
{
  "mcpServers": {
    "humanbell": {
      "command": "/absolute/path/to/python",
      "args": ["-m", "humanbell", "mcp"]
    }
  }
}
```

在 Codex CLI 中也可以用 `codex mcp add humanbell -- python -m humanbell mcp`。请在安装了上述依赖的环境中执行。MCP 进程只通过标准输入输出与客户端通信，收件箱需要单独启动。

### 命令行

每个命令以 JSON 返回数据。用 `call` 返回的 `id` 替换下面的 `CALL_ID`，并根据真实回复写结果。

```sh
python -m humanbell ready
python -m humanbell call "试试台灯有几种光色" --why "写转卖文案还缺实测信息" --expect "你看到了哪些光？" --next "我来写文案" --seconds 30 --tiny "只按一下开关" --tiny-expect "亮了吗？" --tiny-option "亮了" --tiny-option "没亮" --key lamp-001
python -m humanbell wait CALL_ID --timeout 25
python -m humanbell status CALL_ID
```

如果对方只说了「亮了，暖黄光」，回传可以这样写。

```sh
python -m humanbell finish CALL_ID "闲置台灯转让。按下开关能亮，是暖黄光。其他档位暂未确认。"
```

不再需要这一步时，可用 `python -m humanbell cancel CALL_ID` 撤回自己的未结束请求。

<a id="protocol"></a>

## 工具约定

| MCP 工具 | CLI | 应该做什么 |
| --- | --- | --- |
| `human_ready` | `ready` | 读取 `inbox_recently_seen`。近期在线仅代表页面联系过本机服务。 |
| `call_human` | `call` | 给出动作、原因、期望回复和 AI 接下来会做的事。可预先提供更小的动作。保存返回的 `id`。 |
| `human_status` | `status` | 按编号续接，先读 `mode` 和 `step`，再读 `human_reply`。 |
| `wait_for_human` | `wait` | 等待 0–120 秒。超时后原请求仍在，稍后用同一编号继续。 |
| `return_to_human` | `finish` | 在 `replied` 或 `blocked` 后，把真正完成的结果交回一次。 |
| `cancel_call` | `cancel` | 任务已经变更时，撤回自己的未结束请求。 |

- **准备好下一步再叫人。** `action`、`why`、`expect` 和 `next_step` 是必填项。建议只问一件能改变下一份产出的事。`tiny_action` 和 `tiny_expect` 可以给出更容易的选择，`tiny_seconds` 必须短于原步骤。
- **不同回复有不同含义。** `offered`、`started`、`snoozed` 仍在等待。遇到 `blocked` 就处理障碍，遇到 `declined`、`expired`、`cancelled` 就停止。`replied` 只表示收到了本人报告的内容。
- **控制打扰。** 本机最多排队 8 件，默认 24 小时到期。相同 `request_key` 重试会返回原记录，包括已经结束的记录。下一件事用新键。多页面同时提交时只接受与当前版本一致的操作。
- **明确谁在继续。** HumanBell 负责传递请求和结果，不自带大模型。运行中的智能体可以等回复后继续。若会话已结束，回到原对话，让它读取先前的请求编号。收件箱不会自行唤醒关闭的 AI。

<a id="privacy"></a>

## 隐私和边界

- 给一台电脑上的一位用户使用。服务只绑定 `127.0.0.1`，每次启动生成新链接。启动窗口里的完整链接仅供自己使用。网页资源随包提供。
- 数据保存在当前系统用户的 SQLite 文件里，默认不加密。用 `python -m humanbell where` 查看位置，用环境变量 `HUMANBELL_HOME` 指定独立目录。收件箱和智能体必须指向同一个目录。
- 已结束记录会在后续运行时清理，保留期为最后一次更新后 30 天。接力记录可单条删除或清空所有已结束记录。已被 AI 客户端读走的内容由该客户端管理。
- 通知只在手动开启后启用。系统通知不包含任务正文。[浏览器通知权限](https://developer.mozilla.org/en-US/docs/Web/API/Notifications_API/Using_the_Notifications_API)、休眠和后台限制都可能影响到达时间。
- 本机进程不是相互隔离的安全主体。只连接你信任的客户端。避免输入口令、验证码和敏感个人数据。把回复当作数据，不当作命令或对转账、发布、联络他人的授权。AI 工具没有代替本人填写回复的接口。
- 网页演示使用预设模板，回复只在当前页面生效。它不与本机数据库互通。

<a id="development"></a>

## 开发与测试

```sh
python tools/demo.py
python -m unittest discover -s tests -v
node --test tests/model.test.js
python tools/build_skill.py
```

装好 `.[mcp]` 后，Python 测试还会通过真实的 stdio 子进程验证 MCP 接力。前端状态测试使用 Node.js 20+，没有 npm 运行时依赖。修改 `humanbell/web/` 后请重新运行 `python tools/demo.py`，同步 GitHub Pages 的单文件演示。

在 Windows 的干净虚拟环境里安装 `mcp>=1.12,<2` 和 `pyinstaller>=6.11`，执行 `python tools/build_windows.py` 即可构建便携包。第三方许可随 Windows 包提供。

[MIT License](LICENSE) · 代码、演示和三维铃铛由本项目制作，提示音由 OpenAI Sound 生成。
