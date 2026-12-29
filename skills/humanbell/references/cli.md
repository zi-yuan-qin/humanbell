# Local helper

Replace `bell.py` below with the absolute path to `scripts/bell.py` in this skill. Use Python 3.10+. The helper inherits `HUMANBELL_HOME` when set. The agent and the inbox must use the same local user and database.

```sh
python bell.py ready
python bell.py call "试试台灯能切换几种光色" --why "转卖文案还缺一条实测信息" --expect "告诉我看到了哪几种光" --next "我来写一版如实描述的文案" --seconds 30 --tiny "只按一下开关，亮了吗？" --tiny-seconds 5 --tiny-expect "回我亮或没亮就好" --tiny-option "亮了" --tiny-option "没亮" --key lamp-example-1
python bell.py wait CALL_ID --timeout 25
python bell.py status CALL_ID
python bell.py finish CALL_ID "根据你说的实测情况，文案可以写「闲置台灯，按下开关能亮。其他档位暂未测试。」"
```

Use the reply to write the actual result. Send arguments as separate values, never interpolate replies into shell scripts. To withdraw an obsolete pending request use `python bell.py cancel CALL_ID`. A previous request key replays the original call. Use a unique one per real step.

The local user can start their inbox with `python bell.py serve --open`. It prints a private link. Opening the inbox is optional. Never start the UI without their request.
