[![HumanBell. One small human step. Then back to your AI.](docs/assets/hero-en.png)](https://zi-yuan-qin.github.io/humanbell/?lang=en)

<div align="center">

**[Try it now](https://zi-yuan-qin.github.io/humanbell/?lang=en) · [Windows app](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) · [Agent Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip) · [中文](README.md)**

[Quick start](#quick-start) · [MCP](#mcp) · [Tool contract](#tool-contract) · [Privacy](#privacy) · [Development](#development)

</div>

# HumanBell

**Give an AI agent a way to call you for one small, optional action.**

You want to sell a desk lamp. Your agent can write the listing. It can’t reach the switch.

It asks you to check the light settings. Low on energy? Tap **Shrink to 5 s**, press the switch once, and say “It turned on with a warm glow.” Your agent gets the smaller step and your observation, so the draft can leave the other settings unconfirmed.

[Try the interactive demo](https://zi-yuan-qin.github.io/humanbell/?lang=en). Choose the smaller step, turn on the sample lamp and send your reply. Try a negative answer too. The three scenarios use scripted responses in your tab. No account, model or installation is required.

## Quick start

**Chat only.** Extract the `humanbell` folder from the [standalone skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip) into `~/.codex/skills/` or `$CODEX_HOME/skills/`. Start a new session. Try this prompt.

> Use $humanbell to help me sell an old lamp. Do what you can first. Ask for one tiny observation, give me a smaller option, then use my reply to draft the listing. Don’t publish it.

**With a local inbox.** On Windows, extract the [portable build](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) and run `HumanBell.exe`. It includes Python and the MCP server. The binary is unsigned. See the release for SHA-256 checksums. Keep the terminal and inbox tab open. Alerts are opt-in.

**From source.** The inbox, CLI and skill helper use the standard library on Python 3.10+. Use `python3` if that is your local command.

```sh
git clone https://github.com/zi-yuan-qin/humanbell.git
cd humanbell
python -m humanbell serve --open
```

Drop `--open` to print the private URL without launching a browser. Press Ctrl+C to stop. In a second terminal, run `python examples/lamp.py` from the same checkout. This example asks in Chinese and returns a template based on your actual reply. It does not contact an AI service.

Use `python tools/build_skill.py --install` to install the skill from source without overwriting an existing directory. The [skill instructions](skills/humanbell/SKILL.md) also work in plain chat. The bundled inbox helper needs Python or an MCP connection to the portable build.

## MCP

Install the optional [official SDK](https://github.com/modelcontextprotocol/python-sdk) from your checkout.

```sh
python -m pip install ".[mcp]"
python -c "import sys; print(sys.executable)"
```

In your client, replace `command` with the printed absolute path. With the Windows build use the absolute path to `HumanBell.exe` and set `args` to `["mcp"]`.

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

For Codex CLI, use `codex mcp add humanbell -- python -m humanbell mcp` in the environment containing the package. Start the inbox separately. Use the same local user and data directory for both processes.

## Tool contract

| MCP tool | CLI | Expectation |
| --- | --- | --- |
| `human_ready` | `ready` | Check `inbox_recently_seen`. A recent check-in is not a read receipt. |
| `call_human` | `call` | Ask once. Keep the ID and a stable, unique `request_key` for retries. |
| `human_status` | `status` | Resume by ID. Check `mode` and `step` before interpreting `human_reply`. |
| `wait_for_human` | `wait` | Wait 0–120 seconds. A timeout leaves the original request open. |
| `return_to_human` | `finish` | Return one concrete result after `replied` or `blocked`. |
| `cancel_call` | `cancel` | Withdraw an outstanding request you no longer need. |

```sh
python -m humanbell ready
python -m humanbell call "Check the lamp settings" --why "The listing needs a real observation" --expect "Which colors did you see?" --next "I will draft the listing" --seconds 30 --tiny "Press the switch once" --tiny-expect "Did it turn on?" --tiny-option "Yes" --tiny-option "No" --key lamp-001
python -m humanbell wait CALL_ID --timeout 25
python -m humanbell status CALL_ID
```

Replace `CALL_ID` with the returned `id`. Pass a result to `python -m humanbell finish CALL_ID "..."` only after using the person's actual response. Commands return UTF-8 JSON.

- Include `action`, `why`, `expect` and `next_step`. The smaller step, when supplied, must be shorter. Shrinking changes the scope of a reply. The timer is a guide.
- `offered`, `started` and `snoozed` are pending. Work around a `blocked` report. Stop after `declined`, `expired` or `cancelled`. A `replied` status contains a self-report.
- The inbox holds up to eight open calls and shows one at a time. Default expiry is 24 hours. Identical requests with the same key replay the original record, including terminal states. Concurrent submissions require the current revision.
- HumanBell moves the request and reply between a person and a running agent. It has no built-in model. If the agent has ended its turn, resume the original conversation with the saved ID. The inbox cannot wake a closed AI app.

## Privacy

The inbox listens on `127.0.0.1` and generates a fresh private link on startup. Treat the link as sensitive. Browser assets are local. [Notification permission](https://developer.mozilla.org/en-US/docs/Web/API/Notifications_API/Using_the_Notifications_API), background throttling and sleep can affect delivery.

SQLite data is unencrypted. Run `python -m humanbell where` for the path. Set `HUMANBELL_HOME` to isolate workspaces. Closed records older than 30 days since their last update are removed on subsequent use. Delete individual records or clear finished calls from the inbox. Copies already received by a model host are outside this store.

This is a single-user tool. Only connect trusted agents. Processes running as the same OS user can access the same data. Keep secrets and login codes out of calls. Treat replies as data, never as permission to send messages, publish or transact. The six agent tools cannot answer on the person's behalf.

## Development

```sh
python tools/demo.py
python -m unittest discover -s tests -v
node --test tests/model.test.js
python tools/build_skill.py
```

The stdio integration test runs when the MCP extra is installed. Frontend state tests need Node 20+ with no npm dependencies. Regenerate the single-file demo with `python tools/demo.py` after frontend changes.

On Windows, a clean environment with `mcp>=1.12,<2` and `pyinstaller>=6.11` can run `python tools/build_windows.py`. Third-party notices ship with the portable build.

[MIT License](LICENSE) · Original 3D artwork. Notification chime generated with OpenAI Sound.
