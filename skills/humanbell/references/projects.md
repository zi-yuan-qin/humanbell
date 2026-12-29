# Project handoffs

The desktop, web client, CLI and MCP adapter use the same local account and database. A project has at most 48 steps. Use this structure for a goal where more than one person-only action is necessary. Keep the real project title, rationale, and output in the user's language.

## Make a plan

Example of an editable plan for taking a working prototype through a field test. The AI can prepare the rollout checklist independently while waiting for real measurements. Replace the sample details and key for each new project. Pass this object to `start_project`, or save UTF-8 JSON to the task workspace and run `python -B bell.py start-project plan.json`.

```json
{
  "project_key": "prototype-session-001",
  "name": "桌面原型试用",
  "goal": "交付一版有现场反馈的原型和一份可核对的发布清单",
  "steps": [
    {"id":"build","owner":"ai","title":"完成原型和检查说明","after":[]},
    {"id":"field","owner":"human","title":"在自己的屏幕上看实际效果","after":["build"]},
    {"id":"checks","owner":"ai","title":"核对版本与发布包","after":["build"]},
    {"id":"revise","owner":"ai","title":"按真实反馈修改原型","after":["field"]},
    {"id":"accept","owner":"human","title":"感受更新版的操作是否顺手","after":["revise"]},
    {"id":"deliver","owner":"ai","title":"交付成品和已知限制","after":["accept","checks"]}
  ]
}
```

## Drive it from the agent

Write each result only after doing the work. Replace `bell.py` with the full path to `scripts/bell.py` next to this skill. Use argument arrays, keep replies separate from commands, and use the actual IDs from JSON.

| MCP tool | Local CLI arguments | Meaning |
| --- | --- | --- |
| `human_ready` | `ready` | Check availability before ringing. |
| `start_project` | `start-project plan.json` | Save the returned project ID. Reuse the same key on a retry. |
| `project_status` | `project PROJECT_ID` | Read the graph, real replies, readiness and unresolved gaps. |
| `record_step` | `record PROJECT_ID build "实际产出或文件位置"` | Finish a ready AI step. |
| `call_human` | `call "在你现在的屏幕上看一下小窗" --project PROJECT_ID --step field --context "原型已启动" --why "只有你能判断是否遮住常用内容" --expect "哪个位置会被挡住？" --next "我会给出布局调整" --seconds 15 --option "没有遮挡" --option "挡住了内容" --tiny "只看右下角" --tiny-expect "能看清吗？" --key UNIQUE_REQUEST_KEY` | Call one human step when it is ready. Save the returned call ID. |
| `wait_for_human` | `wait CALL_ID --timeout 30` | Wait after doing independent work. Timeout is not refusal. |
| `return_to_human` | `finish CALL_ID "真实调整结果"` | Report the promised result. A replied step now unlocks its dependants. |
| `record_step` with `adapted=true` | `record PROJECT_ID field "保留默认布局，尚未实机确认" --adapted` | Only for a blocker, refusal, cancellation, expiry, or missing response. Never record a fictional human success. |
| `cancel_project` | `cancel-project PROJECT_ID` | Stop the project, preserving history. This does not terminate unrelated processes. |

## Interpret the state

- `ready_ai` lists actionable machine steps. `ready_human` lists eligible human steps. There is at most one open or unanswered handoff per project. The local inbox can hold several different projects.
- `needs_follow_up` lists real answers awaiting a receipt. Read `steps[].human_reply`, `mode`, `step` and `call_id`. A user choosing the five-second version may not have completed the full action.
- `blocked` includes unavailable human steps. Handle the obstacle before advancing. Do not pressure someone who declined. An adapted project ends as `completed_with_gaps`.
- On a new turn, use the project ID from the original conversation or the widget’s copyable resume prompt. Never claim a reply woke a closed client.
- Carry the project forward to actual deliverables. A plan or a status update alone is not the outcome.
