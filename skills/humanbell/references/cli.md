# Local helper

Use Python 3.10+ and the absolute path to `scripts/bell.py` inside this skill. Keep the AI and the desktop on the same machine and local account with the same `HUMANBELL_HOME`, if set. In a release build `HumanBell.exe` accepts the same arguments as `python bell.py`.

```sh
python -B bell.py ready
python -B bell.py humancall "和场地方谈周六的档期和费用" --context "30 人分享会，议程和预算表已准备好。" --why "你可以了解对方的实际条件，并争取合适的方案。" --brief "我们想借周六下午两点到五点的场地，30 人，怎么计费？请问投影、音响和布场是否另计？可以保留报价到哪天？只了解条件，先不承诺预订。" --expect "带回档期、总价、额外费用和限制。" --next "我据此更新预算，拟一封跟进邮件。" --pocket "30 人，周六 14–17 点。问总价、设备、布场和有效期。先不下订。" --key meetup-venue-unique
python -B bell.py wait CALL_ID --after REVISION --timeout 25
python -B bell.py status CALL_ID
```

Use the actual task ID, revision and question ID. `--brief-file PATH` can replace `--brief` with up to 5,000 UTF-8 characters. `--pocket` is optional up to 320 characters. Use `--days N` for a 1–365 day inactivity window, 30 by default. For a project include `--project PROJECT_ID --step READY_HUMAN_STEP`. Keep one request key across retries.

| State | Agent action |
| --- | --- |
| `working` or `waiting_external` | Record the latest revision and continue independent work. |
| `needs_help` | Read the actual question before `python bell.py assist CALL_ID QUESTION_ID "问问自带设备能否减免费用。"` |
| `assisted` | Wait for the person to bring back findings. |
| `status=replied` | Use the actual `human_reply`, produce the promised work and run `python bell.py finish CALL_ID "真实结果或文件位置"`. |
| Cancel obsolete work | `python bell.py cancel CALL_ID` after checking for a concurrent reply. |

Use separate process arguments. Never interpolate user notes into a shell. A helper exit code of zero only means the command ran. A closed conversation needs to be resumed. A continuation prompt can be as short as “用 $humanbell 续接 CALL_ID，读进展，回答求助，拿到结果后继续。”

The user can optionally open their local browser inbox with `python bell.py serve --open`. Keep the private URL out of logs and conversations.
