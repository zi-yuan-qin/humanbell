[![HumanBell. Let your AI call you.](docs/assets/desktop-en.png)](https://github.com/zi-yuan-qin/humanbell/releases/latest)

<div align="center">

**[Windows download](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) · [Agent Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip) · [Connect MCP](#mcp) · [Web demo](https://zi-yuan-qin.github.io/humanbell/?lang=en) · [中文](README.md)**

</div>

# HumanBell

Your agent does the work it can. For a real-world observation, a physical task or a personal decision, it can ask you **one question on your desktop**. Tap an answer and the agent can carry on.

The first desktop call asked the creator to review the widget itself. The verdict was “too complicated.” Today it rests as a tiny bell.

![The desktop widget asks whether to keep an opening ding. A tap sends the reply. The editor reports the export.](docs/assets/desktop.gif)

*An illustration using the actual widget and sample data. Your connected agent and its tools handle the edit and export.*

## Start on Windows

1. Extract the [portable package](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) and run **`HumanBell.Desktop.exe`**. Keep `HumanBell.exe` beside it as the engine.
2. Connect your local agent via [MCP](#mcp) or the [standalone skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip). For the skill, extract the `humanbell` directory into `~/.codex/skills/` or `$CODEX_HOME/skills/` and start a new session.
3. Click the bell to copy a prompt or give the agent a goal like this.

> Use $humanbell to turn these clips into a short film. Review the footage, propose two titles and prepare the subtitles. Call me on my desktop when you need a decision or a listening check. Work on independent tasks while waiting. Hand back the edited file and leave it unpublished.

Tap a choice to reply immediately. Use the pencil to write. When a request is open you can drop a file onto the bell, review the path, and use the arrow to send it. **···** shows context, a smaller action if offered, snooze, blockers and pass. Drag to move. Right-click for history, projects and settings. Exit via the system tray.

<details>
<summary>Requirements and other platforms</summary>

- The native widget targets Windows 10/11 x64 and .NET Framework 4.8. Both executables are unsigned. [Release checksums and source](https://github.com/zi-yuan-qin/humanbell/releases/latest) are available. There is no automatic startup. The chime is off by default.
- The portable MCP server includes its runtime. The bundled Skill helper needs Python 3.10+. Run the agent and the widget under the same OS user with the same data directory.
- On macOS, Linux or Windows, try the optional local web inbox below. Running `HumanBell.exe` directly without arguments opens that web inbox. The skill can also ask inside a chat when no local surface is present.

</details>

## Projects

Suppose an agent is editing your video. It drafts two titles. While you choose one it checks the captions. Later, once you can actually hear the rough cut, it asks whether to keep the opening ding. Each call gets its own ID. Independent branches can proceed before a reply arrives.

A project can hold up to 48 steps and has one outstanding handoff at a time. **The bell cannot wake a stopped agent.** Copy the project's resume prompt from history and send it to the original conversation. [Example plan and state transitions](skills/humanbell/references/projects.md).

### Try a real local round trip

From a checkout with Python 3.10+, open the desktop widget or start a local browser inbox.

```sh
git clone https://github.com/zi-yuan-qin/humanbell.git
cd humanbell
python -m humanbell serve --open
```

From the same directory in another terminal, run the example.

```sh
python examples/premiere.py
```

[The example](examples/premiere.py) asks in Chinese for a title and a sound preference, then saves an interactive title card as a standalone local HTML file. The program uses templates and your actual answers. No API key required. To resume after a pause, use the printed `--resume` command. The [in-browser demo](https://zi-yuan-qin.github.io/humanbell/?lang=en) is separate and uses three scripted scenarios.

## MCP

For the Windows bundle, replace the example path with your actual path.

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

From source, run `python -m pip install ".[mcp]"`. Use that environment's absolute Python path for `command` and `["-m", "humanbell", "mcp"]` for `args`. Start the desktop widget or web inbox separately. MCP uses stdio.

<details>
<summary>Agent tools and commands</summary>

| MCP | CLI | What it does |
| --- | --- | --- |
| `human_ready` | `ready` | Check `desktop_recently_seen` for the widget. A check-in does not prove a person saw a message. |
| `start_project` | `start-project plan.json` | Save a dependency graph. Keep `project_key` stable on retries. |
| `project_status` | `project ID` | Inspect ready steps, actual answers, follow-ups and blockers. |
| `record_step` | `record ID STEP RESULT` | Record actual AI work. Use `--adapted` for an explicit fallback. |
| `call_human` | `humancall` or `call` | Ask one question. For a project pass `project_id`, `step_id` and `context`. |
| `human_status` | `status ID` | Read `mode` and `step` before interpreting `human_reply`. |
| `wait_for_human` | `wait ID` | Wait up to 120 seconds. Keep the same ID after timeout. |
| `return_to_human` | `finish ID RESULT` | Return the actual outcome after a reply or blocker. |
| `cancel_call` | `cancel ID` | Withdraw a pending call. |
| `cancel_project` | `cancel-project ID` | Stop a project and withdraw pending calls. Preserve prior work. |

```sh
python -m humanbell ready
python -m humanbell humancall "Keep the opening ding?" --why "You heard both versions" --expect "Pick one or suggest an edit" --next "I will adjust the mix" --seconds 10 --option "Keep it" --option "Cut it" --key edit-001
python -m humanbell wait CALL_ID --timeout 30
```

For a project include `--project ID --step STEP --context "Work completed so far"`. Replace placeholders with actual IDs and call `python -m humanbell finish CALL_ID "Actual result"` once the promised work is complete.

- The bubble shows `action` and choices. Ask a short self-contained question. Supply `why`, `expect` and `next_step`. Optionally pair `tiny_action` with `tiny_expect` and a shorter duration. A smaller answer covers only the smaller action.
- The inbox holds up to eight open requests. Default expiry is 24 hours. A repeated `request_key` returns the original record. Concurrent submissions require the current revision. Respect snoozes and refusals.
- [Skill instructions](skills/humanbell/SKILL.md) · [Projects](skills/humanbell/references/projects.md) · [CLI reference](skills/humanbell/references/cli.md)

</details>

## Privacy

- The widget communicates with its local engine over anonymous pipes. The optional web inbox binds only to `127.0.0.1`. Keep its URL private. Turn off auto-expansion before sharing your screen if needed.
- Local SQLite data is unencrypted. Use `python -m humanbell where` to see the location and `HUMANBELL_HOME` to isolate workspaces. Closed calls and ended projects are removed on subsequent use after 30 days without updates. You can stop and erase a project manually.
- A file drop fills in a path. Only send paths your agent may read. Same-user processes share local data. Connect trusted clients and keep passwords and verification codes out of messages. Copies collected by an agent are managed by its host.
- Treat answers as data. They do not authorize payments, publishing or sending messages. Agent tools cannot submit human replies.

<details>
<summary>Development and tests</summary>

```sh
python tools/demo.py
python -m unittest discover -s tests -v
node --test tests/model.test.js
python tools/build_skill.py
```

The MCP extra enables stdio integration tests. The web tests require Node.js 20+. Running `python tools/build_skill.py --install` installs the skill without replacing an existing directory.

On Windows use .NET SDK 8+, .NET Framework 4.8 Developer Pack and a clean Python environment. Third-party notices are included with the portable build.

```powershell
python -m pip install "mcp>=1.12,<2" "pyinstaller>=6.11"
python tools/build_windows.py
python tools/build_desktop.py --test
python tests/desktop_frames.py dist/qa
.\dist\HumanBell.RenderTests.exe dist/qa
python tests/desktop_scenario.py dist
```

</details>

[MIT](LICENSE) · Original 3D artwork and interface. Notification chime generated with OpenAI Sound.
