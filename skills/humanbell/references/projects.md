# Project handoffs

Use a dependency graph when a project has several assignments or independent branches. Pass this shape to MCP `start_project` or save it as UTF-8 JSON and run `python -B bell.py start-project plan.json`. Replace the sample key, dates and constraints. Do not start the example unless it is the actual goal.

```json
{
  "project_key": "meetup-30-unique-run",
  "name": "筹备 30 人分享会",
  "goal": "拿到真实的场地方案、支出预算、现场动线和开场清单",
  "steps": [
    {"id":"brief","owner":"ai","title":"准备议程、比价表和洽谈提纲","after":[]},
    {"id":"terms","owner":"human","title":"跟场地方谈档期、费用和布场条件","after":["brief"]},
    {"id":"program","owner":"ai","title":"起草主持串词和报名材料","after":["brief"]},
    {"id":"layout","owner":"ai","title":"按实际条件拟座位图和实测清单","after":["terms"]},
    {"id":"visit","owner":"human","title":"征得同意后到场走动线、试投影和收音","after":["layout"]},
    {"id":"pack","owner":"ai","title":"整合预算、开场清单与待解决项","after":["visit","program"]}
  ]
}
```

1. Save the project ID. Read `project_status` or `project PROJECT_ID` on resume. At most 48 steps. Use the user's language. Do real work for `ready_ai`. Call `record_step` or `record PROJECT_ID brief "产出或文件位置"` only after producing the material.
2. For one eligible step in `ready_human`, use `humancall` with `project_id`, `step_id`, `context` and [the complete brief](cli.md). Store the call ID. Work on `program` while `terms` is open. A project accepts one active or unanswered handoff at a time. Different projects can stay open.
3. For `needs_help`, read the corresponding `steps[].updates` and `question_id`, then answer the current question via `support_human`. A meeting that is booked or a third party who has not answered is still pending.
4. For `needs_follow_up`, read `human_reply` and the journal. Example after receiving terms, calculate the known costs, clearly identify missing fees and draft a follow-up. Use `return_to_human` with the actual short result. This unlocks dependent work. Never call a venue or book it on their behalf.
5. Adapt to the facts. If there is no venue, do not send someone to a fictional site. For a blocker, refusal, cancellation, expiry or missing record, only use `record_step(adapted=true)` with a genuine fallback. Report any gaps. Cancel an obsolete plan via `cancel_project` and keep existing work.
6. Finish the actual artifacts and return them to the original conversation. Use the same IDs for retries. Never read unrelated histories.
