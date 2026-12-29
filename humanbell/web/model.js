/* Pure view model. No network, clock, browser globals or storage required. */
(function (scope) {
  "use strict";
  const active = (c) => !!c && ["offered", "started", "snoozed"].includes(c.status);
  const focus = (calls) =>
    calls.find((c) => c.status === "started") || calls.find((c) => c.status === "offered");
  const step = (c) => (c.mode === "tiny" ? c.tiny : c.step);
  const formatTime = (seconds) => {
    const t = Math.max(0, Math.ceil(seconds));
    return [Math.floor(t / 60), t % 60].map((n) => String(n).padStart(2, "0")).join(":");
  };
  const scenes = [
    {
      zh: [
        "卖台灯",
        "试试台灯有几种光色",
        "转卖文案还缺一条实测信息。",
        "看到了哪几种光？",
        "我来写一版如实描述的转卖文案。",
        ["暖黄光和白光", "只看到暖黄光", "没亮"],
        "只按一下开关",
        "亮了吗？回我一句就行。",
        ["亮了，暖黄光", "亮了，白光", "没亮"],
      ],
      en: [
        "Sell a lamp",
        "Check the lamp’s light modes",
        "The listing needs one detail from a real test.",
        "Which light colors do you see?",
        "I’ll draft the listing using only what you saw.",
        ["Warm and cool white", "Only warm light", "Didn't turn on"],
        "Press the switch once",
        "Did it turn on?",
        ["Yes, warm light", "Yes, white light", "Didn't turn on"],
      ],
    },
    {
      zh: [
        "写周报",
        "挑一件这周做成的小事",
        "周报的结构有了，第一句还缺个真实例子。",
        "用一句话说说你做了什么。",
        "我来把它写成周报的第一段。",
        ["改完了首页", "跟客户确认了需求", "带新人熟悉流程"],
        "只说一个动词",
        "这周你做过哪个动作？",
        ["整理", "沟通", "测试"],
      ],
      en: [
        "Weekly update",
        "Pick one small win this week",
        "The outline is ready. All it needs is a real example.",
        "What did you get done?",
        "I’ll write the opening of your update.",
        ["Revised our homepage", "Confirmed the brief", "Helped a teammate onboard"],
        "Give me one verb",
        "What kind of work did you do?",
        ["Organize", "Discuss", "Test"],
      ],
    },
    {
      zh: [
        "录视频",
        "把这两句开场白念一遍",
        "A「我把自己做成了 AI 的工具。」\nB「今天，AI 喊我干活了。」",
        "哪句念起来更顺口？",
        "我来把它写成前两个镜头。",
        ["A 更顺", "B 更顺", "都太长了"],
        "凭第一感觉选一句",
        "不用试读，选 A 或 B 就好。",
        ["A", "B"],
      ],
      en: [
        "Film a short",
        "Read both opening lines aloud",
        "A “I turned myself into an AI tool.”\nB “My AI just gave me a job.”",
        "Which sounds more natural?",
        "I’ll turn it into the first two shots.",
        ["A sounds better", "B sounds better", "Both are too long"],
        "Just pick your first instinct",
        "No reading aloud. A or B?",
        ["A", "B"],
      ],
    },
  ];
  function demoCall(index, lang, now) {
    const [, action, why, expect, next_step, options, tinyAction, tinyExpect, tinyOptions] =
      scenes[index][lang];
    return {
      id: "demo-" + index,
      revision: 1,
      status: "offered",
      mode: "full",
      created_at: now,
      updated_at: now,
      started_at: null,
      snoozed_until: null,
      expires_at: now + 86400,
      reply: null,
      receipt: null,
      why,
      next_step,
      step: { action, expect, seconds: [30, 60, 20][index], options },
      tiny: { action: tinyAction, expect: tinyExpect, seconds: 5, options: tinyOptions },
    };
  }

  function outcome(index, lang, c) {
    const value = c.reply;
    const t = (zh, en) => (lang === "zh" ? zh : en);
    if (c.status === "blocked") {
      return [
        t(
          "那就先不试。文案留一句「通电情况还没确认」，这样写也诚实。",
          "We can skip testing. I’ve marked the power status as unconfirmed.",
        ),
        t(
          "先留一行「本周进展待补充」，把周报其他部分写完。",
          "I’ll leave a placeholder for progress and move on with the outline.",
        ),
        t(
          "先留个无声镜头。画面从桌上的铃铛慢慢推近，叮的一声再切标题。",
          "Let’s open without dialogue. Push in on the bell, then cut to the title on the ding.",
        ),
      ][index];
    }
    if (index === 0) {
      if (["没亮", "Didn't turn on"].includes(value))
        return t(
          "闲置台灯转让。刚才试了一下，按下开关没亮，原因还不清楚。请按待检修状态考虑。",
          "Desk lamp for sale. It didn’t light up during a quick test. Cause unknown. Please treat it as needing inspection.",
        );
      if (["亮了，暖黄光", "只看到暖黄光", "Yes, warm light", "Only warm light"].includes(value))
        return t(
          "闲置台灯转让。刚试了一下，按下开关能亮，是暖黄光。其他档位暂未确认。",
          "Desk lamp for sale. I just switched it on and saw a warm glow. Other settings haven’t been confirmed.",
        );
      if (["亮了，白光", "Yes, white light"].includes(value))
        return t(
          "闲置台灯转让。按下开关能亮，实测看到白光。其他档位暂未确认。",
          "Desk lamp for sale. It turned on with white light. Other settings haven’t been confirmed.",
        );
      if (["暖黄光和白光", "Warm and cool white"].includes(value))
        return t(
          "闲置台灯转让。刚试过，能在暖黄光和白光之间切换。",
          "Desk lamp for sale. Just tested it and switched between warm and cool white light.",
        );
      return t(
        "闲置台灯转让。试用记录「" + value + "」。其余情况暂未确认。",
        "Desk lamp for sale. Test note — “" + value + "”. Other details unconfirmed.",
      );
    }
    if (index === 1) {
      if (c.mode === "tiny")
        return t(
          "本周重点是「" + value + "」。其中一件具体的事是____，带来的变化是____。",
          "This week’s focus — " + value + ". One example was ____. The change I observed was ____.",
        );
      return t(
        "本周进展\n这周我" +
          value.replace(/[。.]$/, "") +
          "。下一步，我会跟进这件事的实际效果，再把反馈补进来。",
        "This week’s progress\n" +
          value.replace(/[.]$/, "") +
          ". Next, I’ll check how it went and add any feedback.",
      );
    }
    if (["A", "A 更顺", "A sounds better"].includes(value))
      return t(
        "镜头一，特写键盘。旁白「我把自己做成了 AI 的工具。」\n镜头二，铃铛一响，屏幕弹出一件只用五秒的小事。",
        "Close on a keyboard. “I turned myself into an AI tool.”\nCut on the ding to a five-second request.",
      );
    if (["B", "B 更顺", "B sounds better"].includes(value))
      return t(
        "镜头一，铃铛响。旁白「今天，AI 喊我干活了。」\n镜头二，切到台灯开关。字幕「就按一下。」",
        "A bell rings. “My AI just gave me a job.”\nCut to a lamp switch. Caption — “One press.”",
      );
    if (["都太长了", "Both are too long"].includes(value))
      return t(
        "镜头一，黑屏响一声铃。字幕「轮到我了。」\n镜头二，台灯亮起。",
        "A ding in the dark. “My turn.”\nCut to the lamp turning on.",
      );
    return t(
      "镜头一，字幕「" + value + "」。\n镜头二，切到一张五秒任务卡。",
      "First shot — “" + value + "”.\nThen cut to a five-second action.",
    );
  }

  function advance(c, event, now, value = "", minutes = 10) {
    if (!active(c)) throw Error("closed");
    const n = { ...c, updated_at: now, revision: c.revision + 1 };
    if (event === "wake" && c.status === "snoozed") {
      n.status = "offered";
      n.snoozed_until = null;
    } else if (event === "decline") {
      n.status = "declined";
      n.snoozed_until = null;
    } else if (c.status === "snoozed") throw Error("unavailable");
    else if (event === "shrink" && c.mode === "full" && c.tiny) {
      n.mode = "tiny";
      n.status = "offered";
      n.started_at = null;
    } else if (event === "start" && c.status === "offered") {
      n.status = "started";
      n.started_at = now;
    } else if (event === "snooze") {
      n.status = "snoozed";
      n.started_at = null;
      n.snoozed_until = now + minutes * 60;
    } else if (["reply", "block"].includes(event) && value.trim()) {
      n.status = event === "reply" ? "replied" : "blocked";
      n.reply = value.trim();
    } else throw Error("invalid");
    return n;
  }
  const api = { active, focus, step, formatTime, scenes, demoCall, outcome, advance };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else scope.HumanBell = api;
})(globalThis);
