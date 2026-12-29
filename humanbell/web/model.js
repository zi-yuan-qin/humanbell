/* Same task and journal shapes as the local inbox. The offline demo runs on rules. */
(function (scope) {
  "use strict";
  const active = (c) =>
    !!c && ["offered", "started", "snoozed"].includes(c.status);
  const focus = (calls) =>
    calls.find((c) => c.status === "started" && c.kind !== "activity") ||
    calls.find((c) => c.status === "offered") ||
    calls.find((c) => c.status === "started");
  const step = (c) => (c.mode === "tiny" ? c.tiny : c.step);
  function formatTime(seconds) {
    const t = Math.max(0, Math.ceil(seconds));
    return [Math.floor(t / 60), t % 60]
      .map((n) => String(n).padStart(2, "0"))
      .join(":");
  }
  const scenes = [
    {
      zh: {
        name: "谈场地",
        project: "筹办 30 人分享会",
        action: "跟场地方谈谈周六的报价",
        context: "我排好了分享会流程，预算表还缺场地方的实际报价。",
        why: "请你跟负责人聊聊哪些费用可以谈。",
        expect: "带回档期、全包价和附加条件。",
        next_step: "我来算人均成本，拟一封跟进邮件。",
        brief:
          "开场可以这样说\n我们想在周六下午两点到五点办一场 30 人的分享会，有合适的空间吗？\n\n· 投影和音响算在总价里吗？\n· 能提前多久布场？超时怎么收费？\n· 这个报价能保留到哪天？\n\n先问清条件，不承诺预订。",
        advice:
          "可以问「如果我们自己带设备，费用会有变化吗？」再请对方把布场时间和额外费用写进报价。",
        hint: "写下档期、布场时间和限制等。下方可填写报价。",
      },
      en: {
        name: "Negotiate",
        project: "A meetup for 30",
        action: "Talk to the venue manager",
        context:
          "I drafted the schedule. The budget still needs a real quote for a room for 30.",
        why: "You can negotiate terms in person.",
        expect: "Bring back availability, prices and conditions.",
        next_step: "I’ll calculate the cost per guest and draft a follow-up.",
        brief:
          "We’re looking for space for 30 people from 2 to 5 on Saturday. Is a room available?\n\n· Does the price cover the projector and audio?\n· How much setup time is included? What about overtime?\n· How long can you hold the quote?\n\nGather terms without making a booking.",
        advice:
          "Ask how the rate changes if you bring your own gear. Get setup time and extra fees in writing.",
        hint: "Note the time slot, setup and any restrictions. Add prices below if known.",
      },
    },
    {
      zh: {
        name: "访谈用户",
        project: "找到用户放弃的原因",
        action: "约一位流失用户，听他讲上次经历",
        context:
          "我梳理了注册到首次使用的流程。只有对方知道当时为什么停了下来。",
        why: "请你找一位愿意聊的人，听完故事再追问。",
        expect: "带回一句匿名原话、卡住的环节和后来的选择。",
        next_step: "我会把观察整理成访谈卡，列出下次需要验证的事。",
        brief:
          "先征得对方同意。可以这样开口\n想听听你上次用它的经历，方便聊十分钟吗？我只记匿名笔记。\n\n· 上一次打开时，你想完成什么？\n· 能带我从头走一遍吗？在哪停下来了？\n· 后来你用什么办法解决的？\n\n少介绍产品。不要记录姓名、联系方式或未经同意的录音。",
        advice:
          "把「你会不会用」换成「上次遇到这件事，后来你怎么办的？」对方说完后再追问一个具体细节。",
        hint: "把原话放在引号里。写实际经过，省去可识别身份的细节。",
      },
      en: {
        name: "Interview",
        project: "Understand drop-off",
        action: "Interview someone who stopped using the product",
        context:
          "I mapped the signup flow. Only that person can tell us what happened.",
        why: "Find a willing participant and listen before probing.",
        expect:
          "Bring back an anonymous quote, a sticking point and what happened next.",
        next_step: "I’ll organize the account and propose what to test next.",
        brief:
          "Ask for consent first. Could you walk me through your last experience? I’d like to take anonymous notes.\n\n· What were you trying to get done?\n· Where did you stop?\n· What did you do instead?\n\nLeave out names and contact details. No recordings without consent.",
        advice:
          "Ask what they actually did the last time, then wait for a concrete detail before probing further.",
        hint: "Include an anonymized quote, the sticking point and what happened next.",
      },
    },
    {
      zh: {
        name: "跑现场",
        project: "让活动现场顺利开场",
        action: "去会场彩排一次，走完整条动线",
        context:
          "我画好了签到和演讲流程。现场的视线、声音和拥堵情况还需要实测。",
        why: "请你以第一次到场的观众身份走一遍。",
        expect: "带回实际用时、看不清或听不见的位置和现场限制。",
        next_step: "我会据此更新开场检查单，标出要复测的位置。",
        brief:
          "征得场地方同意后，从入口出发。\n\n· 走到签到台，用了多久？哪个岔口容易走错？\n· 坐到最后一排，读一下投影上的最小字。\n· 请同伴在台上说句话，换座位听听。\n\n只记位置和情况，避免拍到旁人。",
        advice: "一次只换一个条件。先换座位，再换音量，记录哪一次解决了问题。",
        hint: "从哪里走到哪里？现场哪个位置看不清、听不见？还有什么没试？",
      },
      en: {
        name: "Field test",
        project: "Rehearse the event",
        action: "Walk the venue as a first-time guest",
        context:
          "I outlined check-in and the opening. Sight lines, sound and queues need an on-site test.",
        why: "Only an on-site test will reveal the awkward spots.",
        expect: "Report actual timings, problem seats and venue constraints.",
        next_step: "I’ll turn the observations into a preflight checklist.",
        brief:
          "Get permission from the venue first.\n\n· Time the walk to check-in. Where was the route unclear?\n· Read the smallest slide text from the last row.\n· Ask a colleague to speak on stage and listen from different seats.\n\nRecord the location, not bystanders.",
        advice:
          "Change one thing at a time. Try another seat before adjusting the sound. Note which change made a difference.",
        hint: "Describe where the issue appeared, what you tried and what remains untested.",
      },
    },
  ];
  function demoCall(index, lang, now) {
    const scene = scenes[index][lang];
    return {
      ...scene,
      id: "demo-" + index,
      kind: "activity",
      project_name: scene.project,
      step: { action: scene.action, expect: scene.expect, options: [] },
      created_at: now,
      updated_at: now,
      status: "offered",
      mode: "full",
      phase: "offered",
      revision: 1,
      updates: [],
      reply: "",
      receipt: "",
      expires_at: now + 30 * 86400,
    };
  }
  function price(value) {
    const raw = String(value ?? "").trim();
    if (!raw) return null;
    if (!/^\d{1,8}(?:\.\d{1,2})?$/.test(raw)) throw Error("amount");
    return Math.round(Number(raw) * 100);
  }
  function budget(rent, equipment, lang) {
    const zh = lang === "zh";
    const room = price(rent),
      extra = price(equipment);
    const fmt = (cents) => (cents / 100).toFixed(2).replace(/\.00$/, "");
    const cost = (n) =>
      n === null ? (zh ? "待确认" : "unknown") : "¥" + fmt(n);
    const known = room !== null && extra !== null;
    const line = zh
      ? "场租 " + cost(room) + "  /  设备 " + cost(extra)
      : "Room " + cost(room) + "  /  Equipment " + cost(extra);
    return (
      line +
      "\n" +
      (known
        ? zh
          ? "两项合计 " +
            cost(room + extra) +
            "，30 人，人均 " +
            cost(Math.round((room + extra) / 30)) +
            "。"
          : "Subtotal " +
            cost(room + extra) +
            " for 30 guests, " +
            cost(Math.round((room + extra) / 30)) +
            " each."
        : zh
          ? "报价还不完整，暂不计算总价。"
          : "Missing charges. Total left open.")
    );
  }
  function outcome(index, lang, c, amounts = {}) {
    const zh = lang === "zh";
    if (index === 0) {
      const subtotal = budget(amounts.rent, amounts.equipment, lang);
      const terms = subtotal.split("\n")[0];
      return (
        subtotal +
        "\n\n" +
        (zh
          ? "回信草稿\n您好，谢谢您介绍场地。我们这边记下的情况是「" +
            c.reply +
            "」。报价记录为 " +
            terms +
            "。请帮忙核对以上信息，并提供含设备、布场及超时计费规则的书面报价，注明有效期。我们收到后再评估。"
          : "Draft follow-up\nThanks for discussing the space. My notes read “" +
            c.reply +
            "”. Recorded terms are " +
            terms +
            ". Could you check these details and send an itemized quote with equipment, setup, overtime and a validity date? We’ll review the terms before deciding.")
      );
    }
    if (index === 1)
      return (
        (zh ? "访谈卡 · 单次观察\n" : "Interview note · One account\n") +
        c.reply +
        (zh
          ? "\n\n下一轮访谈\n找一位完成同样任务的人，请他回忆同一环节。比较两人的实际做法，再判断是否值得改流程。"
          : "\n\nNext interview\nFind someone who finished the same task. Compare their actions at this step before revising the flow.")
      );
    return (
      (zh ? "开场前复测单\n现场记录\n" : "Preflight checklist\nObserved\n") +
      c.reply +
      (zh
        ? "\n\n□ 按上面的路线重走并计时\n□ 请另一位同伴复测记录中的位置\n□ 把尚未解决的问题和备用方案交给现场负责人"
        : "\n\n□ Time the route once more\n□ Have a second person check the reported positions\n□ Share unresolved issues and fallbacks with the venue lead")
    );
  }
  function advance(c, event, now, value = "", minutes = 10) {
    if (!active(c)) throw Error("closed");
    const n = { ...c, updated_at: now, revision: c.revision + 1 };
    const body = value.trim();
    if (event === "wake" && c.status === "snoozed") {
      n.status = c.started_at != null ? "started" : "offered";
      n.snoozed_until = null;
    } else if (event === "decline") {
      n.status = "declined";
      n.snoozed_until = null;
    } else if (c.status === "snoozed") throw Error("unavailable");
    else if (event === "start" && c.status === "offered") {
      n.status = "started";
      n.started_at = now;
      n.phase = "working";
    } else if (event === "snooze") {
      n.status = "snoozed";
      n.snoozed_until = now + minutes * 60;
    } else if (["progress", "waiting", "question"].includes(event) && body) {
      if (body.length > 3000) throw Error("invalid");
      n.status = "started";
      n.started_at ??= now;
      n.updates = [...n.updates, { event, by: "human", text: body, at: now }];
      n.phase = event === "waiting" ? "waiting_external" : "working";
      if (event === "question") {
        n.updates.push({
          event: "advice",
          by: "agent",
          text: n.advice,
          at: now,
        });
        n.phase = "assisted";
      }
    } else if (event === "reply" && body) {
      if (
        /^(ok|okay|yes|done|完成|已完成|好|确认|收到|好的|搞定|聊完了|已联系)[ 。.!！]*$/i.test(
          body,
        )
      )
        throw Error("need_outcome");
      n.status = "replied";
      n.reply = body;
      n.phase = "delivered";
    } else throw Error("invalid");
    return n;
  }
  const api = {
    active,
    focus,
    step,
    formatTime,
    scenes,
    demoCall,
    outcome,
    budget,
    advance,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else scope.HumanBell = api;
})(globalThis);
