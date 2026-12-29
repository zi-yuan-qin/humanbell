[![HumanBell · Some work needs you.](docs/assets/desktop-en.png)](https://github.com/zi-yuan-qin/humanbell/releases/latest)

<div align="center">

**[Windows download](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) · [Agent Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip) · [MCP](#mcp) · [Try the demo](https://zi-yuan-qin.github.io/humanbell/?lang=en) · [中文](README.md)**

</div>

# HumanBell

**Your AI prepares the brief. You take it into the world. The agent continues with what you learn.**

Say you are organizing a meetup for 30. An agent can draft the schedule, run sheet and budget. To find out whether the venue will include a projector and allow early setup, you need a real conversation with the manager.

With `humancall` the agent hands you the negotiation, including opening words, questions and the terms to bring back. Record a meeting for tomorrow, ask the agent what to follow up on, then report the actual quote. With ¥1,200 in rent and ¥300 for equipment, it can cost those items at ¥50 per guest and draft a response.

![A venue negotiation, a request for help and a cost breakdown](docs/assets/desktop.gif)

*Illustrated walkthrough with native widget views and fictional data. The [offline demo](https://zi-yuan-qin.github.io/humanbell/?lang=en) offers negotiation, interviewing and field testing. It uses local rules. No upload, messaging or model connection.*

<a id="quickstart"></a>

## Put it on your desktop

1. Extract the [portable Windows build](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Windows-x64.zip) and run **`HumanBell.Desktop.exe`**. Keep `HumanBell.exe` beside it.
2. Extract the [Skill](https://github.com/zi-yuan-qin/humanbell/releases/latest/download/HumanBell-Skill.zip). Place its `humanbell` directory under `~/.codex/skills/` or the `skills` folder of your custom `CODEX_HOME`. Start a new session. Alternatively, [connect through MCP](#mcp).
3. Give your agent the outcome you want. Here is a starting point.

> Use $humanbell to understand why people abandon our signup flow. Review the feedback and prepare an interview guide. I’ll invite a willing participant and ask about their last experience. Use my notes to separate facts from assumptions and design a testable change. Leave outreach to me.

Open **Brief** to take the full text or scan a short plain-text pocket note when supplied. Under **Write**, share progress, record that you’re waiting on someone, or ask for help. Those updates keep the job open. **Deliver** hands back the actual outcome. Dropping a file stages its editable local path for review.

Use the title or “···” for context and the option to decline. Drag the bell to move it. Right-click for history, projects and settings. The bell starts quiet, does not launch at login, and exits from the system tray.

**When an agent session stops**, copy the resume prompt from the bell into the original chat. An active client can wait on changes and answer questions while it works on independent steps. The bell cannot start a model or wake a closed session.

<details>
<summary>Requirements and upgrades</summary>

- Windows 10/11 x64 with .NET Framework 4.8. The unsigned portable build includes the local engine, QR encoder and MCP server. Check SHA-256 against the [release](https://github.com/zi-yuan-qin/humanbell/releases/latest) or build from source.
- Run the agent and the inbox under the same local user and data directory. The bundled Skill helper needs Python 3.10+. Use `python -m humanbell serve --open` from source for a local browser inbox on macOS, Linux or Windows. In a chat-only environment the Skill can hand over the brief in the original conversation.
- To upgrade, exit the previous widget, extract the new release, update the Skill or restart the MCP client, and keep the same data directory. In 1.2, `humancall` takes a brief. Old quick prompts remain available through CLI `call` and MCP `call_human`.
</details>

## What belongs in a HumanCall?

| Project | Agent prepares | You do | Agent continues |
| --- | --- | --- | --- |
| Research | A research question and a neutral guide | Interview a willing participant about an actual event | Identify evidence gaps and design a follow-up study |
| Delivery | Alternatives and points of disagreement | Facilitate the discussion and surface commitments | Minutes, owners and draft follow-ups |
| Event | Route and checklist | Walk the route and try the audio and projection | Revise the plan, signs and contingencies |
| Film | Shot list and rehearsal notes | Perform and collect authorized footage | Edit, caption and export |

A single project can have several handoffs. While you negotiate, the agent can draft the host script. After it has the real terms, it can plan seating and prepare an on-site rehearsal. [Dependency example](skills/humanbell/references/projects.md) · [Field briefs](skills/humanbell/references/fieldwork.md)

### Run an interview from source

With the bell or local inbox running, try the [Chinese-language interview example](examples/interview.py) from the project root. It needs Python 3.10+ and no API key.

```sh
python examples/interview.py --wait 60
```

This creates a real local assignment. A template-based worker prepares the guide and a comparison question, handles help requests while running, and generates `humanbell-interview/interview.html` after you deliver the notes. Repeat the command in the same folder to resume. Use a separate `--out` directory per interview. Get consent and keep notes anonymous. Connect your own agent for reasoning about actual findings.

<a id="agents"></a>
<a id="mcp"></a>

## Connect via MCP

Change the example path to the location of the portable engine.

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

For a source install, run `python -m pip install ".[mcp]"`. Use that environment’s Python executable as the command with `["-m", "humanbell", "mcp"]` as arguments. Start the desktop widget or local web inbox separately.

<a id="protocol"></a>
<details>
<summary>Agent protocol</summary>

Use `human_ready` before `humancall`. Save the returned `id` and `revision`. Reuse the same `request_key` across retries. `human_status` and `wait_for_human` return the journal. Pass `after_revision` to listen for changes.

```sh
python -m humanbell ready
python -m humanbell humancall "Negotiate with the venue" --why "You can discuss terms in person" --brief "Ask about Saturday 2–5, capacity for 30, AV, setup and overtime. Gather terms only." --expect "Bring back availability, costs and constraints." --next "I will update the budget and draft a reply." --key meetup-venue-001
python -m humanbell wait CALL_ID --after 1 --timeout 25
```

On `waiting_external` the assignment is still open. For `needs_help` read `updates` and answer the current `question_id` with `support_human`. After `replied` use `human_reply` to produce the promised work, then `return_to_human`. Only a reply with a receipt unlocks dependent work. Cancel an obsolete request with `cancel_call`. Plan with `start_project`, `project_status`, `record_step` and `cancel_project`.

The brief allows 5,000 characters, optionally via a UTF-8 `--brief-file`. Pocket notes allow 320, progress notes 3,000 and final reports 8,000. The default 30-day window renews when someone starts the assignment, sends an update or answers a question. Set `--days` from 1 to 365. [CLI guide](skills/humanbell/references/cli.md).
</details>

<a id="privacy"></a>

## Data and consent

- The native app uses local process pipes. The optional web inbox binds to `127.0.0.1`. Keep its link private. Disable automatic opening before screen sharing.
- Windows protects unsent desktop field drafts for the current user. SQLite history is local plaintext accessible to processes under that account. Find it with `python -m humanbell where` or isolate via `HUMANBELL_HOME`. Closed records are cleaned up after 30 days of inactivity on subsequent use. Exported files are yours to manage.
- The pocket QR encodes only the label HumanBell and the short note. Anyone nearby can scan it. Leave out credentials and personal information. A connected agent can read files at authorized paths. Copies already collected by a client follow that client's own retention rules.
- Agent tools have no human reply operation. Replies do not grant authority to contact other people, spend, sign or publish.

<a id="development"></a>
<details>
<summary>Build and test</summary>

```sh
python tools/demo.py
python -m unittest discover -s tests -v
node --test tests/model.test.js
python tools/build_skill.py
```

Install the MCP extra for stdio tests. The web tests use Node.js 20+. `python tools/build_skill.py --install` preserves existing installs. Windows builds require .NET SDK 8+, .NET Framework 4.8 Developer Pack and an isolated Python environment.

```powershell
python -m pip install "mcp>=1.12,<2" "pyinstaller>=6.11" "qrcode>=8,<9"
python tools/build_windows.py
python tools/build_desktop.py --test
python tests/desktop_frames.py dist/qa
.\dist\HumanBell.RenderTests.exe dist/qa
python tests/desktop_scenario.py dist
```

</details>

[MIT](LICENSE) · Original 3D scenes and interface. Notification chime generated with OpenAI Sound.
