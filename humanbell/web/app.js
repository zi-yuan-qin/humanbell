/* Shared renderer for the offline demo, GitHub Pages and the local inbox. */
(function () {
  "use strict";
  const M = window.HumanBell;
  const $ = (s) => document.querySelector(s);
  const root = $("#app");
  const hosted = document.documentElement.dataset.mode === "demo";
  const path = (name) => (window.HB_ASSETS || {})[name] || name;
  const source = "https://github.com/zi-yuan-qin/humanbell";
  const download = source + "/releases/latest";
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (x) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[x],
    );
  const readPref = (key) => {
    try {
      return sessionStorage.getItem("hb:" + key);
    } catch {
      return null;
    }
  };
  const pref = (key, value) => {
    try {
      sessionStorage.setItem("hb:" + key, value);
    } catch {
      /* Memory only. */
    }
  };
  const params = new URLSearchParams(location.search);
  let lang =
    params.get("lang") === "en"
      ? "en"
      : readPref("lang") === "en"
        ? "en"
        : "zh";
  const t = (zh, en) => (lang === "zh" ? zh : en);
  const icons = {
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    arrow: '<path d="M4 12h16m-7-7 7 7-7 7"/>',
    shrink: '<path d="M3 3l7 7m0-6v6H4m17 11-7-7m0 6v-6h6"/>',
    copy: '<rect x="8" y="8" width="13" height="13" rx="3"/><path d="M15 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h1"/>',
    replay: '<path d="M3 5v6h6M4 10a8.3 8.3 0 1 1 1 7"/>',
    check: '<path d="m4 12 5 5L20 6"/>',
    power: '<path d="M12 2v10m-5-7a9 9 0 1 0 10 0"/>',
    external: '<path d="M6 18 18 6M7 6h11v11"/>',
    bell: '<path d="M9 20q3 4 6 0M4 17h16l-2-3V9a6 6 0 0 0-12 0v5Z"/>',
    mute: '<path d="M9 20q3 4 6 0M6 7a6 6 0 0 1 12 2v4M6 10v4l-2 3h13M3 3l18 18"/>',
  };
  const icon = (name) =>
    `<svg viewBox="0 0 24 24" class="icon" aria-hidden="true">${icons[name]}</svg>`;
  const btn = (id, content, cls = "link", extra = "") =>
    `<button type="button" data-action="${id}" class="${cls}" ${extra}>${content}</button>`;
  const external = (url, content, cls = "") =>
    `<a href="${url}" target="_blank" rel="noopener noreferrer" class="${cls}">${content}</a>`;
  const repo = () => external(source, "GitHub " + icon("external"), "link");
  const sec = (n) => t(n + " 秒", n + " s");
  const realNow = () => Date.now() / 1000;
  let skew = 0;
  const now = () => realNow() + (demo ? 0 : skew);
  const clock = (stamp) =>
    new Date(stamp * 1000).toLocaleTimeString(
      lang === "zh" ? "zh-CN" : "en-US",
      {
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      },
    );
  const title = () =>
    t("HumanBell · 有些事，得你出面", "HumanBell · Some work needs you");
  let token = "";
  if (!hosted) {
    token = location.hash.slice(1) || readPref("session") || "";
    if (location.hash) {
      pref("session", token);
      history.replaceState(null, "", location.pathname + location.search);
    }
  }
  let demo = hosted;
  let scene = 0,
    committing = false,
    online = null,
    ticket = 0;
  let calls = [],
    signature = "",
    blocking = false,
    answering = false,
    historyOpen = false;
  let confirming = "",
    pinned = "",
    notices = false,
    ping,
    toastTimer,
    lastFocus;
  let sample = null;
  const drafts = new Map();
  const items = () => (demo ? [sample] : calls);
  const primary = () => {
    if (demo) return sample;
    const visible = calls.find((c) => c.id === pinned);
    return visible || M.focus(calls);
  };
  const toast = (msg) => {
    const el = $("#notice");
    el.textContent = msg;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.textContent = "";
    }, 3700);
  };
  const draftKey = (c) =>
    c.id + ":" + c.mode + (blocking ? ":block" : ":answer");
  const label = (status) =>
    ({
      offered: t("等你接手", "Offered"),
      started: t("正在做", "Started"),
      snoozed: t("稍后再做", "Snoozed"),
      replied: t("已回复", "Replied"),
      blocked: t("卡住了", "Blocked"),
      cancelled: t("已撤回", "Withdrawn"),
      expired: t("已过期", "Expired"),
      declined: t("已婉拒", "Declined"),
    })[status];
  const prompt = () =>
    t(
      "用 $humanbell 推进这个项目。先做你能做的。需要我出面沟通、实地走访或亲手操作时，用 humancall 把这件工作连同提纲和要带回的结果交给我。中途可以给我建议，拿到真实结果后继续完成项目。我的目标是",
      "Use $humanbell for this project. Do your part first. Use humancall for conversations or fieldwork that need me. Prepare the brief, answer questions along the way and continue with my actual findings. My goal is ",
    );

  function header() {
    const flag = demo
      ? t("互动演示", "Demo")
      : online === false
        ? t("已断开", "Offline")
        : online
          ? t("本机已连接", "Local")
          : t("连接中", "Connecting");
    const toggle = demo
      ? hosted
        ? external(
            source,
            '<span class="github-text">GitHub</span>' + icon("external"),
            "row",
          )
        : btn("leave", t("回收件箱", "Inbox"))
      : btn(
          "notify",
          icon(notices ? "bell" : "mute") +
            '<span class="optional">' +
            (notices
              ? t("提醒已开", "Alerts on")
              : t("开启提醒", "Enable alerts")) +
            "</span>",
          "row",
          `aria-label="${t("声音与提醒", "Sound and alerts")}" aria-pressed="${notices}"`,
        );
    return `<header><div class="brand"><img width="36" height="36" alt="" src="${path("bell.svg")}">HumanBell</div>
      <div class="tools"><span class="flag ${demo ? "demo" : online === false ? "off" : ""}">${flag}</span>
      <nav aria-label="${t("工具", "Tools")}">${toggle}${btn("lang", t("EN", "中文"), "lang")}</nav></div></header>`;
  }

  let view = "",
    record = "progress",
    amounts = { rent: "", equipment: "" };
  const demoStates = new Map();
  const dispatches = () => ({
    progress: t("进展", "Progress"),
    waiting: t("等回复", "Waiting"),
    question: t("求助", "Ask AI"),
    reply: t("交结果", "Deliver"),
    advice: demo ? t("示例建议", "Example tip") : t("AI 建议", "From AI"),
  });
  function fieldIntro(c) {
    const delivered = c.status === "replied";
    const heading = delivered
      ? c.receipt
        ? t("这是交回的成果", "Here’s the result")
        : t("等 AI 接手", "Back to AI")
      : t("有些事，得你出面", "Some work needs you");
    const sub = demo
      ? t(
          "试着接手一件现场工作，带回你谈到的条件或亲眼看到的情况。演示只在本页运行。",
          "Try a real-world assignment. Bring back the terms you negotiated or what you saw. The demo runs on this page.",
        )
      : t(
          "带着 AI 准备的提纲出发。中途可以求助，回来后交成果。",
          "Take the brief. Ask for support along the way. Bring back what happened.",
        );
    const switches = demo
      ? `<div class="scenes" role="group" aria-label="${t("切换场景", "Scenes")}">${M.scenes.map((s, i) => btn("scene", esc(s[lang].name), "", `aria-pressed="${scene === i}" data-scene="${i}"`)).join("")}</div>`
      : "";
    return `<div class="intro"><div class="aside-copy"><div class="kicker">HUMANCALL / ${delivered ? "RETURN" : "FIELD"}</div><h1>${heading}<em>${t("。", ".")}</em></h1><p>${sub}</p></div><figure class="art bell"><img alt="" src="${path("mascot.webp")}"></figure>${switches}</div>`;
  }
  function timeline(c) {
    if (!c.updates?.length) return "";
    return `<details class="log"><summary>${t("往来记录", "Field journal")} · ${c.updates.length}</summary>${[
      ...c.updates,
    ]
      .reverse()
      .map(
        (u) =>
          `<div class="note"><b>${dispatches()[u.event]} · ${esc(new Date(u.at * 1000).toLocaleString(lang === "zh" ? "zh-CN" : "en-GB"))}</b><p class="prose" dir="auto">${esc(u.text)}</p></div>`,
      )
      .join("")}</details>`;
  }
  function fieldCard(c) {
    const status = {
      working: t("进行中", "In progress"),
      waiting_external: t("等对方回复", "Waiting for a response"),
      needs_help: t("等 AI 帮忙", "Waiting for AI"),
      assisted: demo
        ? t("示例建议", "Example tip")
        : t("AI 来信", "AI responded"),
    }[c.phase];
    const title = `<div class="dotlabel">${esc(status || c.project_name || "HumanCall")}</div><h2 tabindex="-1">${esc(c.step.action)}</h2>`;
    const last = c.updates?.at(-1);
    const lead = last
      ? `<p class="quote" dir="auto">${esc(last.text)}</p>`
      : `<p class="prose" dir="auto">${esc(c.context || c.why)}</p>`;
    const sendBack = btn("close-view", t("返回任务", "Back to task"));
    if (view === "brief")
      return (
        title +
        `<div class="prose brief" dir="auto">${esc(c.brief)}</div><div class="return">${esc(c.step.expect)}</div>
      <div class="actions">${btn("copy-brief", icon("copy") + t("复制提纲", "Copy brief"), "btn secondary")}
      ${c.status === "offered" ? btn("start", t("我去办", "Start this assignment"), "btn primary") : btn("write", t("写记录", "Write a note"), "btn primary")}</div><div class="trail">${sendBack}</div>`
      );
    if (view === "write") {
      const isFinal = record === "reply";
      const question = {
        progress: t("做到哪里了？", "What have you done so far?"),
        waiting: t(
          "在等谁，何时再联系？",
          "Who are you waiting on? When will you follow up?",
        ),
        question: t(
          "遇到了什么？想请 AI 怎么帮？",
          "What happened? How can your agent help?",
        ),
        reply: c.step.expect,
      }[record];
      const modes = ["progress", "waiting", "question", "reply"]
        .map((d) =>
          btn(
            "mode",
            dispatches()[d],
            "",
            `data-mode="${d}" aria-pressed="${record === d}"`,
          ),
        )
        .join("");
      const priceFields =
        demo && scene === 0 && isFinal
          ? `<div class="prices"><label>${t("场租（元）", "Room (¥)")}<input data-fee="rent" inputmode="decimal" maxlength="11" value="${esc(amounts.rent)}" placeholder="${t("待确认", "Unknown")}"></label>
        <label>${t("设备另收（元）", "Equipment extra (¥)")}<input data-fee="equipment" inputmode="decimal" maxlength="11" value="${esc(amounts.equipment)}" placeholder="${t("已含请填 0", "0 if included")}"></label></div>`
          : "";
      const hint =
        isFinal && demo ? c.hint : t("写下现场情况…", "Your observations…");
      return (
        title +
        `<div class="answer"><div class="scenes modes" role="group" aria-label="${t("记录类型", "Type of note")}">${modes}</div>
        <label for="answer">${esc(question)}</label><textarea id="answer" rows="3" maxlength="${isFinal ? 8000 : 3000}" dir="auto" placeholder="${esc(hint)}">${esc(drafts.get(draftKey(c)) || "")}</textarea>${priceFields}
        <span id="feedback" role="alert"></span>${btn("send", (isFinal ? t("交回实际结果", "Deliver outcome") : t("发送并保留任务", "Send and keep open")) + icon("arrow"), "btn primary")}</div>
        <div class="trail">${sendBack}</div>`
      );
    }
    const note = drafts.has(draftKey(c))
      ? t("继续写", "Continue note")
      : t("写记录", "Write a note");
    const resume =
      !demo && c.phase === "needs_help"
        ? btn("resume", t("复制续接指令", "Copy resume prompt"))
        : "";
    return (
      title +
      lead +
      `<p class="expect">${esc(c.step.expect)}</p>
    <div class="field-actions">${btn("brief", t("带上提纲", "Take the brief"), "btn " + (last ? "secondary" : "primary"))}
      ${btn("write", note, "btn " + (last ? "primary" : "secondary"))}</div>
    <div class="return"><b>AI</b><span>${esc(c.next_step)}</span></div>${timeline(c)}
    <div class="trail">${resume}${!demo && c.expires_at - now() > 600 ? btn("snooze", t("稍后提醒", "Snooze")) : ""}${btn("decline", t("先不接", "Decline"))}</div>`
    );
  }

  function intro(c) {
    if (c?.kind === "activity") return fieldIntro(c);
    const idle = !c;
    const sleep = c?.status === "snoozed";
    const done = c && !M.active(c);
    const tiny = c?.mode === "tiny";
    let heading = t("轮到你了", "Your turn");
    let sub = t(
      "只做这一件，剩下的交给 AI。",
      "One small action. Your agent takes it from there.",
    );
    let tag = "01 / CALL HUMAN";
    if (idle) {
      tag = "HUMANBELL / READY";
      heading = t("等下一声叮", "Ready when you are");
      sub = t(
        "收件箱开着就好。有事需要你时，AI 会把它放到这里。",
        "Leave this inbox open. Your agent can drop a request here when it needs you.",
      );
    } else if (
      sleep ||
      ["declined", "cancelled", "expired"].includes(c.status)
    ) {
      tag = "ON YOUR TERMS";
      heading = t("按你的节奏", "At your pace");
      sub = t("你可以先忙自己的。", "Take the time you need.");
    } else if (done) {
      tag = "03 / BACK TO AI";
      heading = c.receipt
        ? t("接力完成", "Back to you")
        : t("交给 AI 了", "Handed back");
      sub = c.receipt
        ? t(
            "这就是刚才那一步换来的结果。",
            "Here’s what that little step unlocked.",
          )
        : t(
            "回复已经收好。智能体读取后，就能接着做。",
            "The reply is saved. An active agent can pick it up and continue.",
          );
    } else if (tiny || c.status === "started") {
      tag = "02 / YOUR MOVE";
      heading = tiny
        ? t("只做这一小步", "Just this bit")
        : t("慢慢来", "Take your time");
      sub = t(
        "用时只是参考。你随时可以停下来。",
        "The timer is a guide. You can stop anytime.",
      );
    }
    const art = `<figure class="art bell"><img alt="" src="${path("mascot.webp")}"></figure>`;
    return `<div class="intro"><div class="aside-copy"><div class="kicker">${tag}</div>
        <h1>${heading}<em>${t("。", ".")}</em></h1><p>${sub}</p></div>${art}</div>`;
  }

  function field(c, step) {
    const draft = drafts.get(draftKey(c)) || "";
    const hint = blocking
      ? t("哪里卡住了？", "What’s in the way?")
      : step.expect;
    const placeholder = blocking
      ? t("比如，暂时联系不上对方", "For example, I can’t reach them yet")
      : step.options.length
        ? t("也可以直接写一句…", "Or write your own…")
        : t("一句话就好…", "One short reply is enough…");
    const options =
      !blocking && step.options.length
        ? `<div class="options">${step.options
            .map((o, i) =>
              btn(
                "option",
                esc(o),
                "option",
                `data-index="${i}" aria-pressed="${o === draft}"`,
              ),
            )
            .join("")}</div>`
        : "";
    return `<div class="answer"><label for="answer">${esc(hint)}</label>${options}
      <textarea id="answer" maxlength="2000" rows="2" dir="auto" placeholder="${esc(placeholder)}">${esc(draft)}</textarea>
      <span id="feedback" role="alert"></span>
      ${btn("send", (blocking ? t("把困难告诉 AI", "Send blocker") : t("交给 AI", "Send to AI")) + icon("arrow"), "btn primary")}
    </div>`;
  }

  function actionCard(c) {
    if (c.kind === "activity") return fieldCard(c);
    const s = M.step(c),
      running = c.status === "started",
      editing = running || answering || blocking;
    const titleText = blocking
      ? t("换个办法", "Find another way")
      : c.mode === "tiny"
        ? t("小一点的版本", "Tiny version")
        : t("AI 请你做一件事", "One request from AI");
    const eta = `<div class="capsule ${running ? "live" : ""}">${icon("clock")}<span id="clock">${sec(s.seconds)}</span></div>`;
    const smaller =
      c.mode === "full" && c.tiny && !blocking
        ? btn(
            "shrink",
            icon("shrink") +
              t(
                "缩成 " + c.tiny.seconds + " 秒",
                "Shrink to " + c.tiny.seconds + " s",
              ),
            editing ? "link accent" : "btn secondary",
          )
        : "";
    const then = `<div class="return"><b>AI</b><span>${esc(c.next_step)}</span></div>`;
    const edit = editing
      ? field(c, s)
      : `<div class="actions">
       ${btn("start", t("现在开始", "Let’s start") + icon("arrow"), "btn primary")}${smaller}</div>`;
    const links = blocking
      ? btn("back", t("返回任务", "Back to step"))
      : (editing ? smaller : btn("answer", t("已有答案", "Reply now"))) +
        (c.expires_at - now() > 600
          ? btn("snooze", t("10 分钟后", "In 10 min"))
          : "") +
        btn("block", t("卡住了", "Stuck")) +
        btn("decline", t("先不做", "Pass"));
    const project = c.project_name
      ? `<p class="note">${esc(c.project_name)}</p>`
      : "";
    const done = c.context
      ? `<p class="quote">${t("已完成 · ", "Completed · ")}${esc(c.context)}</p>`
      : "";
    return `${project}<div class="split"><div class="dotlabel">${titleText}</div>${eta}</div>
      <h2 tabindex="-1">${esc(s.action)}</h2>
      <p class="prose">${esc(c.why)}</p>${done}${!editing || c.project_id ? then : ""}
      ${edit}<div class="trail">${links}</div>`;
  }

  function summaryCard(c) {
    const snoozed = c.status === "snoozed";
    const copy = c.receipt
      ? btn("copy", icon("copy") + t("复制结果", "Copy result"), "btn dark")
      : "";
    const next = demo
      ? (hosted
          ? external(
              download,
              t("下载本机版", "Get HumanBell") + icon("external"),
              "btn primary",
            )
          : btn("leave", t("回到收件箱", "Back to inbox"), "btn primary")) +
        btn("again", icon("replay") + t("重新试一次", "Try again"))
      : btn(
          "next",
          t("回到收件箱", "Back to inbox") + icon("arrow"),
          "btn secondary",
        );
    let headline =
      demo && c.receipt
        ? t("根据你的记录生成", "Built from your notes")
        : c.receipt
          ? t("AI 交回了结果", "Your result is here")
          : c.status === "replied"
            ? t("回复已保存", "Reply saved")
            : c.status === "blocked"
              ? t("已说明困难", "Blocker shared")
              : snoozed
                ? clock(c.snoozed_until) + t(" 再见", " · next check-in")
                : label(c.status);
    if (c.read_by_agent_at && !c.receipt)
      headline = t("AI 端已读取", "Reply collected");
    let note = "";
    if (snoozed)
      note = t(
        "请保持页面开着。你也可以随时提前继续。",
        "Keep this tab open, or resume whenever you like.",
      );
    else if (c.status === "declined")
      note = t(
        "这次请求已经结束，不会再提醒。",
        "This request has ended. No more reminders.",
      );
    else if (!demo && c.reply && !c.receipt)
      note = t(
        "如果 AI 已暂停，回原对话说「读取刚才的 HumanBell 回复，接着做」。",
        "If the agent stopped, ask it to read the latest HumanBell reply in the original conversation.",
      );
    const receipt = c.receipt
      ? `<div class="receipt"><b>${demo ? t("本页规则生成 · 未发送", "Local example · Nothing sent") : t("AI 的回传", "From your AI")}</b><div class="prose">${esc(c.receipt)}</div></div>`
      : "";
    return `<div class="dotlabel ok">${esc(M.step(c).action)}</div>
      <h2 tabindex="-1">${headline}</h2>${c.reply ? `<p class="quote">${esc(c.reply)}</p>` : ""}
      ${receipt}${timeline(c)}${!demo && c.kind === "activity" && c.status === "replied" && !c.receipt ? btn("resume", t("复制续接指令", "Copy resume prompt"), "link accent") : ""}${note ? `<p class="note">${note}</p>` : ""}
      <div class="actions">${snoozed ? btn("wake", t("现在继续", "Resume now"), "btn primary") + btn("decline", t("先不做", "Pass")) : copy + next}</div>`;
  }

  function idleCard() {
    if (!online)
      return `<div class="dotlabel">HumanBell</div><h2 tabindex="-1">${online === null ? t("正在连接…", "Connecting…") : t("请重新打开本机链接", "Open the private link again")}</h2>
       <p class="prose">${t("请在本机启动 HumanBell，用启动窗口里的完整链接打开收件箱。", "Start HumanBell locally and use the full link from its terminal window.")}</p>
       <div class="actions">${btn("refresh", t("重新连接", "Reconnect"), "btn secondary")}${btn("demo", t("先试试互动演示", "Try the demo"))}</div>`;
    const paused = calls.find((c) => c.status === "snoozed");
    if (paused) return summaryCard(paused);
    return `<div class="dotlabel ok">${t("可以接收请求", "Ready to receive")}</div>
       <h2 tabindex="-1">${t("让 AI 把现场工作交给你", "Receive a real assignment")}</h2>
       <p class="prose">${t("装好 HumanBell Skill 后，把下面这句话发给你的 AI，再告诉它你想做什么。", "After installing the skill, send this prompt to your agent and add a task.")}</p>
       <p class="quote">${esc(prompt())}</p>
       <div class="actions">${btn("prompt", icon("copy") + t("复制给 AI", "Copy prompt"), "btn primary")}
         ${btn("demo", t("先试试互动演示", "Try the demo") + icon("arrow"), "btn secondary")}</div>`;
  }

  function records() {
    if (demo || !calls.length) return "";
    const pending = calls.filter(M.active).length;
    const entries = calls
      .map((c) => {
        const attr = `data-id="${c.id}"`;
        let op =
          M.active(c) && c.status !== "snoozed"
            ? btn("switch", t("打开", "Open"), "link", attr)
            : "";
        if (c.status === "snoozed")
          op = btn("wake", t("现在继续", "Resume"), "link", attr);
        if (!M.active(c))
          op =
            confirming === c.id
              ? btn(
                  "confirm-forget",
                  t("确定删除", "Confirm removal"),
                  "link accent",
                  attr,
                ) + btn("back", t("取消", "Cancel"))
              : btn("forget", t("删除", "Delete"), "link", attr);
        const receipt = c.receipt
          ? `<div class="receipt">
        <div class="prose">${esc(c.receipt)}</div>${btn("copy", icon("copy") + t("复制", "Copy"), "link", attr)}</div>`
          : "";
        return `<article class="history-item">
        <div class="split"><div class="stamp">${label(c.status)} · ${esc(new Date(c.updated_at * 1000).toLocaleString(lang === "zh" ? "zh-CN" : "en-GB"))}</div>
        <div class="row">${op}</div></div>
        <h3>${esc(M.step(c).action)}</h3>
        ${c.status === "snoozed" ? `<p class="note">${clock(c.snoozed_until)} · ${t("再提醒", "Resume")}</p>` : ""}
        ${c.reply ? `<p class="quote">${esc(c.reply)}</p>` : ""}${receipt}${timeline(c)}
        <div class="row">${btn("id", icon("copy") + t("复制请求编号", "Copy ID"), "link", attr)}</div>
      </article>`;
      })
      .join("");
    const clear =
      confirming === "all"
        ? btn(
            "confirm-clear",
            t("永久删除所有已结束记录", "Delete all finished calls"),
            "link accent",
          ) + btn("back", t("取消", "Cancel"))
        : btn(
            "clear",
            t("清空全部已结束记录", "Clear all finished calls"),
            "link",
          );
    return `<details class="panel" id="records" ${historyOpen ? "open" : ""}>
      <summary>${t("接力记录", "History")} · ${t("未结束 ", "Open ")}${pending}</summary>
      <p class="note">${t("显示全部待处理事项和最近 30 条结束记录。删除后 AI 也无法再读取。", "All open calls and up to 30 recent results. Deleted replies cannot be retrieved by an agent.")}</p>
      ${entries}${pending < calls.length ? clear : ""}</details>`;
  }

  function guide() {
    return `<details class="panel" id="guide">
      <summary>${t("怎么让自己的 AI 也能叫我？", "How do I connect my own agent?")}</summary>
      <ol><li>${t("只在聊天里用，可以直接安装 ", "For a chat-only handoff, install the ")}${external(download, "HumanBell Skill")}
        ${t("。没有本地服务时，AI 会在原对话里跟你接力。", ". Without a live inbox it works in chat.")}</li>
        <li>${t("Windows 上完整解压后，双击 HumanBell.Desktop.exe 打开悬浮铃铛，无需浏览器。也可以在源码目录运行以下命令使用网页版。", "On Windows, extract everything and open HumanBell.Desktop.exe for the native widget. For a browser inbox, run this from source.")}
        <code>python -m humanbell serve --open</code></li>
        <li>${t("保持桌面铃铛或本机收件箱打开。在同一台电脑的 AI 中启用 ", "Keep the desktop bell or local inbox open and use the ")}
          ${external(source + "#quickstart", "Skill / MCP")}${t("，把下面的提示词发给它。", " integration on this machine. Send this prompt.")}
          <p class="quote">${esc(prompt())}</p>${btn("prompt", icon("copy") + t("复制提示词", "Copy prompt"), "link accent")}</li>
      </ol>
      <p class="note">${t("桌面提醒需要你主动打开，后台标签页可能延迟。不要在请求里放密码、验证码等隐私内容。", "Notifications require opt-in and a running tab. Background timers may be delayed. Keep secrets and login codes out of calls.")}</p>
      ${demo && hosted ? external(download, t("下载 HumanBell", "Download HumanBell")) : ""}
    </details>`;
  }

  function render(enter = false, focusHeading = false) {
    const previous = $("#answer");
    const editing = previous && previous === document.activeElement;
    const selection = editing
      ? [previous.selectionStart, previous.selectionEnd]
      : null;
    const wasGuideOpen = $("#guide")?.open;
    const c = primary() || items().find((i) => i.status === "snoozed");
    if (c?.id !== lastFocus) {
      view = "";
      record = demo ? "reply" : "progress";
      answering = false;
      blocking = false;
    }
    lastFocus = c?.id;
    let card;
    if (!demo && !online) card = idleCard();
    else if (!c) card = idleCard();
    else
      card =
        M.active(c) && c.status !== "snoozed" ? actionCard(c) : summaryCard(c);
    document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
    document.title =
      (c && M.active(c) && c.status !== "snoozed" && !demo ? "● " : "") +
      title();
    const foot = demo
      ? t(
          "本地互动演示 · 回传由预设规则生成，不连接 AI，也不上传回复。",
          "Interactive demo · Scripted responses, no AI connection or uploads.",
        )
      : t(
          "仅本机 · 关闭启动窗口即停止服务。AI 需要保持运行或稍后读取回复。",
          "Local inbox · Stop the server to disconnect. Your agent must be running or resume later.",
        );
    root.innerHTML =
      header() +
      `<main><div class="board ${enter ? "enter" : ""}">${intro(c)}
      <section class="card" aria-label="${t("当前请求", "Current handoff")}">${card}</section></div>
      ${records()}${guide()}</main><footer class="bottom"><span>${foot}</span>${repo()}</footer>`;
    if (wasGuideOpen) $("#guide").open = true;
    const list = $("#records");
    if (list)
      list.addEventListener("toggle", () => {
        historyOpen = list.open;
      });
    if (selection && $("#answer") && !focusHeading) {
      $("#answer").focus({ preventScroll: true });
      $("#answer").setSelectionRange(...selection);
    } else if (focusHeading && $("h2")) $("h2").focus({ preventScroll: true });
    updateClock();
  }

  function updateClock() {
    const c = primary();
    if (demo && c?.status === "snoozed" && now() >= c.snoozed_until) {
      sample = M.advance(sample, "wake", now());
      render(true);
      return;
    }
    const target = $("#clock");
    if (!target || !c || c.status !== "started") return;
    const left = M.step(c).seconds - (now() - c.started_at);
    target.textContent = left > 0 ? M.formatTime(left) : t("不着急", "No rush");
  }

  async function api(endpoint, args, watch = false) {
    const headers = { Authorization: "Bearer " + token };
    if (watch) headers["X-HumanBell-Since"] = signature;
    if (args) headers["Content-Type"] = "application/json";
    const res = await fetch("/api/" + endpoint, {
      method: args ? "POST" : "GET",
      headers,
      cache: "no-store",
      body: args ? JSON.stringify(args) : undefined,
      credentials: "omit",
      redirect: "error",
    });
    const data = await res.json();
    if (!res.ok) throw Error(data.error || "unknown");
    return data;
  }
  function announce(receipt = false) {
    if (!notices || demo) return;
    if (ping) {
      ping.currentTime = 0;
      ping.play().catch(() => {});
    }
    if (
      document.hidden &&
      "Notification" in window &&
      Notification.permission === "granted"
    ) {
      try {
        const n = new Notification("HumanBell", {
          body: receipt
            ? t("AI 交回了结果。", "Your agent returned a result.")
            : t("有工作需要你出面。", "An assignment needs you."),
          tag: "humanbell",
          icon: "bell.svg",
          silent: true,
        });
        n.onclick = () => {
          window.focus();
          n.close();
        };
      } catch {
        /* In-page status and sound remain available. */
      }
    }
  }
  async function refresh(force = false, watch = false) {
    if (hosted || demo || (committing && !force)) return;
    const revision = ++ticket;
    try {
      if (!token) throw Error("unauthorized");
      const snap = await api("inbox", undefined, watch);
      if (revision !== ticket || demo) return;
      if (snap.unchanged) {
        skew = snap.now - realNow();
        return;
      }
      const before = primary();
      const diff = snap.calls.map((c) => c.id + "." + c.revision).join("|");
      const gotResult =
        online &&
        snap.calls.some(
          (c) => c.receipt && calls.some((x) => x.id === c.id && !x.receipt),
        );
      const incoming =
        !!online &&
        snap.calls.some(
          (c) =>
            (M.active(c) &&
              c.status !== "snoozed" &&
              !calls.some(
                (x) => x.id === c.id && M.active(x) && x.status !== "snoozed",
              )) ||
            (c.phase === "assisted" &&
              calls.some((x) => x.id === c.id && x.phase !== "assisted")),
        );
      const changed = force || !online || diff !== signature;
      skew = snap.now - realNow();
      online = true;
      signature = diff;
      calls = snap.calls;
      if (pinned && !calls.some((c) => c.id === pinned)) pinned = "";
      if (
        !pinned &&
        before &&
        (view || answering || blocking) &&
        calls.some((c) => c.id === before.id)
      )
        pinned = before.id;
      if (gotResult && !pinned && !M.focus(calls))
        pinned = calls.find((c) => c.receipt)?.id || "";
      if (changed) render(!!incoming || !!gotResult || force);
      if (incoming || gotResult) {
        if (gotResult) {
          toast(
            t("收到结果，已放进接力记录。", "Result received. See history."),
          );
          announce(true);
        } else announce();
      }
    } catch {
      if (revision !== ticket || demo) return;
      if (online !== false || force) {
        online = false;
        render();
        toast(
          t(
            "收件箱已断开，正在尝试重连。",
            "Disconnected. Trying to reconnect.",
          ),
        );
      }
    }
  }
  function resetScene(i = 0, switching = false) {
    if (switching && sample) demoStates.set(scene, { sample, amounts });
    demo = true;
    scene = i;
    ticket++;
    blocking = false;
    answering = false;
    record = "reply";
    view = "";
    const previous = switching ? demoStates.get(i) : null;
    if (!switching) demoStates.delete(i);
    sample = previous?.sample || M.demoCall(i, lang, realNow());
    amounts = previous?.amounts || { rent: "", equipment: "" };
    if (!previous) drafts.delete(draftKey(sample));
    render(true);
  }
  function fail(error) {
    const messages = {
      need_outcome: t(
        "请写下实际结果。仍在沟通时可以记一条进展。",
        "Share what happened or send a progress note.",
      ),
      amount: t(
        "请输入有效金额，未知时留空。",
        "Use valid amounts or leave unknowns blank.",
      ),
      log_full: t(
        "记录已满，仍可交回结果。",
        "Journal full. You can still deliver.",
      ),
      stale: t("这件事刚有变化，已重新同步。", "This call changed. Refreshed."),
      too_late: t("稍后会超过截止时间。", "That would go past expiry."),
      closed: t("这件事已经结束。", "This call is finished."),
      invalid: t("请检查回复内容。", "Please check the reply."),
      missing: t("记录不存在，可能已被删除。", "This record was removed."),
      busy: t(
        "请先暂停或完成手头这件事。",
        "Pause or finish the active step first.",
      ),
    };
    toast(
      messages[error.message] ||
        t(
          "操作未确认，请检查连接和当前状态。",
          "Could not confirm. Check the connection and current state.",
        ),
    );
  }
  async function submit(event, c, value = "") {
    if (!c || committing) return;
    committing = true;
    ticket++;
    try {
      if (demo) {
        const next = M.advance(sample, event, now(), value);
        if (event === "reply") {
          next.receipt = M.outcome(scene, lang, next, amounts);
          next.phase = "returned";
        }
        sample = next;
      } else {
        if (event === "clear") {
          await api("clear", { confirm: "clear-history" });
          pinned = "";
        } else {
          await api("act", {
            id: c.id,
            revision: c.revision,
            event,
            value,
            minutes: 10,
          });
          pinned = [
            "reply",
            "block",
            "decline",
            "progress",
            "waiting",
            "question",
            "start",
            "wake",
          ].includes(event)
            ? c.id
            : "";
        }
      }
      if (
        [
          "forget",
          "reply",
          "block",
          "decline",
          "clear",
          "progress",
          "waiting",
          "question",
        ].includes(event)
      ) {
        for (const k of drafts.keys())
          if (event === "clear" || k.startsWith(c.id + ":")) drafts.delete(k);
      }
      view = "";
      record = demo ? "reply" : "progress";
      answering = event === "shrink";
      blocking = false;
      confirming = "";
      if (!demo) await refresh(true);
      render(true, true);
    } catch (err) {
      fail(err);
      if (!demo) await refresh(true);
    } finally {
      committing = false;
    }
  }

  async function toggleAlerts() {
    notices = !notices;
    if (notices) {
      ping = new Audio(path("ding.wav"));
      ping.volume = 0.66;
      ping.play().catch(() => {});
      let allowed = false;
      if ("Notification" in window && window.isSecureContext) {
        try {
          allowed = (await Notification.requestPermission()) === "granted";
        } catch {
          /* Optional */
        }
      }
      toast(
        allowed
          ? t(
              "本次已开启提示音和桌面通知。",
              "Sound and desktop alerts on for this session.",
            )
          : t(
              "已启用页内提示音，系统通知暂不可用。",
              "In-page sound on. Desktop alerts unavailable.",
            ),
      );
    } else toast(t("本次提醒已关闭。", "Alerts are off."));
    render();
  }

  async function copy(value) {
    try {
      if (!value) return;
      await navigator.clipboard.writeText(value);
      toast(t("已复制", "Copied"));
    } catch {
      const area = document.createElement("textarea");
      area.readOnly = true;
      area.value = value;
      area.setAttribute("aria-label", t("手动复制", "Copy manually"));
      const parent = $(".card");
      parent.append(area);
      area.focus();
      area.select();
      toast(t("文字已选中，请手动复制。", "Selected. Copy the text manually."));
      area.onblur = () => area.remove();
    }
  }
  function onInput(c) {
    const a = $("#answer");
    if (!a || !c) return;
    drafts.set(draftKey(c), a.value);
    $("#feedback").textContent = "";
    root
      .querySelectorAll(".option")
      .forEach((el) =>
        el.setAttribute("aria-pressed", String(el.textContent === a.value)),
      );
  }

  root.addEventListener("input", (e) => {
    if (e.target.id === "answer") onInput(primary());
    if (demo && e.target.dataset.fee)
      amounts[e.target.dataset.fee] = e.target.value;
  });
  root.addEventListener("click", async (e) => {
    const b = e.target.closest("button[data-action]");
    if (!b || committing) return;
    const act = b.dataset.action;
    const c = b.dataset.id
      ? items().find((i) => i.id === b.dataset.id)
      : primary() || items().find((i) => i.status === "snoozed");
    if (act === "lang") {
      lang = lang === "zh" ? "en" : "zh";
      pref("lang", lang);
      if (demo) {
        const translate = (old, i) => {
          const fresh = M.demoCall(i, lang, old.sample.created_at);
          old.sample = {
            ...old.sample,
            ...M.scenes[i][lang],
            step: fresh.step,
            project_name: fresh.project_name,
          };
          if (old.sample.receipt)
            old.sample.receipt = M.outcome(i, lang, old.sample, old.amounts);
          return old.sample;
        };
        demoStates.forEach(translate);
        sample = translate({ sample, amounts }, scene);
      }
      render();
    } else if (act === "notify") await toggleAlerts();
    else if (act === "prompt") await copy(prompt());
    else if (act === "copy") await copy(c?.receipt);
    else if (act === "id") await copy(c?.id);
    else if (act === "refresh") await refresh(true);
    else if (act === "demo") resetScene();
    else if (act === "again") resetScene(scene);
    else if (act === "scene") {
      const index = Number(b.dataset.scene);
      if (scene !== index) resetScene(index, true);
    } else if (act === "leave" && !hosted) {
      demo = false;

      blocking = false;
      answering = false;
      await refresh(true);
    } else if (act === "brief" || act === "write" || act === "close-view") {
      view = act === "close-view" ? "" : act;
      render(false, true);
    } else if (act === "mode") {
      record = b.dataset.mode;
      render();
    } else if (act === "copy-brief") await copy(c.brief);
    else if (act === "resume")
      await copy(
        t(
          "用 $humanbell 续接 " +
            c.id +
            "，先读已有记录，回答求助，拿到真实结果后继续做。",
          "Use $humanbell to resume " +
            c.id +
            ". Read the journal, answer questions and continue after delivery.",
        ),
      );
    else if (act === "switch") {
      pinned = c.id;
      historyOpen = false;
      render(true, true);
      $("h2")?.scrollIntoView?.({ block: "nearest" });
    } else if (act === "next") {
      pinned = "";
      render(true);
    } else if (act === "block" || act === "answer") {
      blocking = act === "block";
      answering = !blocking;
      render(false, true);
      if (blocking) $("#answer")?.focus();
    } else if (act === "back") {
      if (!confirming) {
        blocking = false;
        answering = false;
      }
      confirming = "";
      render();
    } else if (act === "option") {
      const a = $("#answer");
      a.value = M.step(c).options[Number(b.dataset.index)];
      onInput(c);
    } else if (act === "send") {
      const a = $("#answer");
      if (a.value.trim().length > a.maxLength) {
        fail(Error("invalid"));
        return;
      }
      if (!a.value.trim()) {
        $("#feedback").textContent =
          c.kind === "activity"
            ? t("请写下具体情况。", "Please describe what happened.")
            : t(
                "先选一个答案或写一句话。",
                "Choose an answer or write a short reply.",
              );
        a.focus();
        return;
      }
      await submit(
        c.kind === "activity" ? record : blocking ? "block" : "reply",
        c,
        a.value.trim(),
      );
    } else if (act === "forget" || act === "clear") {
      confirming = act === "clear" ? "all" : c.id;
      historyOpen = true;
      render();
    } else if (act === "confirm-forget") await submit("forget", c);
    else if (act === "confirm-clear") await submit("clear", c || calls[0]);
    else if (["start", "snooze", "shrink", "decline", "wake"].includes(act))
      await submit(act, c);
  });

  if (hosted) resetScene();
  else {
    render();
    refresh(true);
    async function follow() {
      // Keep at most one long poll in flight. Foreground actions can refresh independently.
      while (true) {
        if (demo || committing || !online || !window.ReadableStream) {
          await new Promise((resolve) => setTimeout(resolve, 2800));
          if (!demo && (!online || !window.ReadableStream)) await refresh();
        } else {
          await refresh(false, true);
        }
      }
    }
    follow();
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) refresh();
    });
  }
  setInterval(updateClock, 500);
})();
