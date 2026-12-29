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
  let lang = params.get("lang") === "en" ? "en" : readPref("lang") === "en" ? "en" : "zh";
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
  const icon = (name) => `<svg viewBox="0 0 24 24" class="icon" aria-hidden="true">${icons[name]}</svg>`;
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
    new Date(stamp * 1000).toLocaleTimeString(lang === "zh" ? "zh-CN" : "en-US", {
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    });
  const title = () => t("HumanBell · 叮你一下", "HumanBell · One small action");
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
    light = false,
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
    demoTimer,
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
  const draftKey = (c) => c.id + ":" + c.mode + (blocking ? ":block" : ":answer");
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
      "用 $humanbell 帮我把一件拖着的事开个头。先做你能做的，轮到我时只叫我做一个 30 秒能完成的动作，再给我一个 5 秒的选择。拿到我的回复后，你接着做，把结果送回来。",
      "Use $humanbell to help me start something I’ve been putting off. Do your part first, give me one 30-second action with a 5-second fallback, then use my reply and return the result.",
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
        ? external(source, '<span class="github-text">GitHub</span>' + icon("external"), "row")
        : btn("leave", t("回收件箱", "Inbox"))
      : btn(
          "notify",
          icon(notices ? "bell" : "mute") +
            '<span class="optional">' +
            (notices ? t("提醒已开", "Alerts on") : t("开启提醒", "Enable alerts")) +
            "</span>",
          "row",
          `aria-label="${t("声音与提醒", "Sound and alerts")}" aria-pressed="${notices}"`,
        );
    return `<header><div class="brand"><img width="36" height="36" alt="" src="${path("bell.svg")}">HumanBell</div>
      <div class="tools"><span class="flag ${demo ? "demo" : online === false ? "off" : ""}">${flag}</span>
      <nav aria-label="${t("工具", "Tools")}">${toggle}${btn("lang", t("EN", "中文"), "lang")}</nav></div></header>`;
  }

  function intro(c) {
    const idle = !c;
    const sleep = c?.status === "snoozed";
    const done = c && !M.active(c);
    const tiny = c?.mode === "tiny";
    let heading = t("轮到你了", "Your turn");
    let sub = t("只做这一件，剩下的交给 AI。", "One small action. Your agent takes it from there.");
    let tag = "01 / CALL HUMAN";
    if (idle) {
      tag = "HUMANBELL / READY";
      heading = t("等下一声叮", "Ready when you are");
      sub = t(
        "收件箱开着就好。有事需要你时，AI 会把它放到这里。",
        "Leave this inbox open. Your agent can drop a request here when it needs you.",
      );
    } else if (sleep || ["declined", "cancelled", "expired"].includes(c.status)) {
      tag = "ON YOUR TERMS";
      heading = t("按你的节奏", "At your pace");
      sub = t("你可以先忙自己的。", "Take the time you need.");
    } else if (done) {
      tag = "03 / BACK TO AI";
      heading = c.receipt ? t("接力完成", "Back to you") : t("交给 AI 了", "Handed back");
      sub = c.receipt
        ? t("这就是刚才那一步换来的结果。", "Here’s what that little step unlocked.")
        : t(
            "回复已经收好。智能体读取后，就能接着做。",
            "The reply is saved. An active agent can pick it up and continue.",
          );
    } else if (tiny || c.status === "started") {
      tag = "02 / YOUR MOVE";
      heading = tiny ? t("只做这一小步", "Just this bit") : t("慢慢来", "Take your time");
      sub = t("用时只是参考。你随时可以停下来。", "The timer is a guide. You can stop anytime.");
    }
    if (demo && !done && !sleep && !tiny && c.status === "offered") {
      sub = [
        t(
          "AI 要帮你卖掉这盏灯。它会写文案，够不着开关。",
          "Your agent can write the listing. It can’t reach the switch.",
        ),
        t(
          "第一句最难写。给 AI 一个真实片段，让它帮你起头。",
          "One real detail can get your weekly update started.",
        ),
        t(
          "开头有两个版本，只有你知道哪句说起来顺口。",
          "Two opening lines. Which one feels right in your voice?",
        ),
      ][scene];
    }
    const lamp = demo && scene === 0;
    const art = lamp
      ? `<figure class="art">
      <button type="button" class="lamp" data-action="light" aria-pressed="${light}">
        <img alt="" src="${path("off.webp")}"><img alt="" class="warm" src="${path("on.webp")}">
        <span class="lamp-label">${icon("power")}<span id="light-label">${light ? t("模拟关灯", "Turn off") : t("模拟开灯", "Turn on")}</span></span>
      </button></figure>`
      : `<figure class="art bell"><img alt="" src="${path("mascot.webp")}"></figure>`;
    const switches = demo
      ? `<div class="scenes" role="group" aria-label="${t("切换场景", "Change scene")}">${M.scenes
          .map((s, i) =>
            btn("scene", esc(s[lang][0]), "", `aria-pressed="${scene === i}" data-scene="${i}"`),
          )
          .join("")}</div>`
      : "";
    return `<div class="intro"><div class="aside-copy"><div class="kicker">${tag}</div>
        <h1>${heading}<em>${t("。", ".")}</em></h1><p>${sub}</p></div>${art}${switches}</div>`;
  }

  function field(c, step) {
    const draft = drafts.get(draftKey(c)) || "";
    const hint = blocking ? t("哪里卡住了？", "What’s in the way?") : step.expect;
    const placeholder = blocking
      ? t("比如，灯不在手边", "For example, the lamp isn’t here")
      : step.options.length
        ? t("也可以直接写一句…", "Or write your own…")
        : t("一句话就好…", "One short reply is enough…");
    const options =
      !blocking && step.options.length
        ? `<div class="options">${step.options
            .map((o, i) =>
              btn("option", esc(o), "option", `data-index="${i}" aria-pressed="${o === draft}"`),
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
            icon("shrink") + t("缩成 " + c.tiny.seconds + " 秒", "Shrink to " + c.tiny.seconds + " s"),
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
        (c.expires_at - now() > 600 ? btn("snooze", t("10 分钟后", "In 10 min")) : "") +
        btn("block", t("卡住了", "Stuck")) +
        btn("decline", t("先不做", "Pass"));
    const project = c.project_name ? `<p class="note">${esc(c.project_name)}</p>` : "";
    const done = c.context ? `<p class="quote">${t("已完成 · ", "Completed · ")}${esc(c.context)}</p>` : "";
    return `${project}<div class="split"><div class="dotlabel">${titleText}</div>${eta}</div>
      <h2 tabindex="-1">${esc(s.action)}</h2>
      <p class="prose">${esc(c.why)}</p>${done}${!editing || c.project_id ? then : ""}
      ${edit}<div class="trail">${links}</div>`;
  }

  function summaryCard(c) {
    const snoozed = c.status === "snoozed";
    const copy = c.receipt ? btn("copy", icon("copy") + t("复制结果", "Copy result"), "btn dark") : "";
    const next = demo
      ? (hosted
          ? external(download, t("下载本机版", "Get HumanBell") + icon("external"), "btn primary")
          : btn("leave", t("回到收件箱", "Back to inbox"), "btn primary")) +
        btn("again", icon("replay") + t("重新试一次", "Try again"))
      : btn("next", t("回到收件箱", "Back to inbox") + icon("arrow"), "btn secondary");
    let headline = c.receipt
      ? t("AI 交回了结果", "Your result is here")
      : c.status === "replied"
        ? t("回复已保存", "Reply saved")
        : c.status === "blocked"
          ? t("已说明困难", "Blocker shared")
          : snoozed
            ? clock(c.snoozed_until) + t(" 再见", " · next check-in")
            : label(c.status);
    if (c.read_by_agent_at && !c.receipt) headline = t("AI 端已读取", "Reply collected");
    let note = "";
    if (snoozed)
      note = t(
        "请保持页面开着。你也可以随时提前继续。",
        "Keep this tab open, or resume whenever you like.",
      );
    else if (c.status === "declined")
      note = t("这次请求已经结束，不会再提醒。", "This request has ended. No more reminders.");
    else if (!demo && c.reply && !c.receipt)
      note = t(
        "如果 AI 已暂停，回原对话说「读取刚才的 HumanBell 回复，接着做」。",
        "If the agent stopped, ask it to read the latest HumanBell reply in the original conversation.",
      );
    const receipt = c.receipt
      ? `<div class="receipt"><b>${demo ? t("预设接力示例", "Example response") : t("AI 的回传", "From your AI")}</b><div class="prose">${esc(c.receipt)}</div></div>`
      : "";
    return `<div class="dotlabel ok">${esc(M.step(c).action)}</div>
      <h2 tabindex="-1">${headline}</h2>${c.reply ? `<p class="quote">${esc(c.reply)}</p>` : ""}
      ${receipt}${note ? `<p class="note">${note}</p>` : ""}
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
       <h2 tabindex="-1">${t("让 AI 叫你做第一件事", "Give your agent a first step")}</h2>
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
        let op = "";
        if (c.status === "snoozed") op = btn("wake", t("现在继续", "Resume"), "link", attr);
        if (!M.active(c))
          op =
            confirming === c.id
              ? btn("confirm-forget", t("确定删除", "Confirm removal"), "link accent", attr) +
                btn("back", t("取消", "Cancel"))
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
        ${c.reply ? `<p class="quote">${esc(c.reply)}</p>` : ""}${receipt}
        <div class="row">${btn("id", icon("copy") + t("复制请求编号", "Copy ID"), "link", attr)}</div>
      </article>`;
      })
      .join("");
    const clear =
      confirming === "all"
        ? btn("confirm-clear", t("永久删除所有已结束记录", "Delete all finished calls"), "link accent") +
          btn("back", t("取消", "Cancel"))
        : btn("clear", t("清空全部已结束记录", "Clear all finished calls"), "link");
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
    const selection = editing ? [previous.selectionStart, previous.selectionEnd] : null;
    const wasGuideOpen = $("#guide")?.open;
    const c = primary() || items().find((i) => i.status === "snoozed");
    if (c?.id !== lastFocus) {
      answering = false;
      blocking = false;
    }
    lastFocus = c?.id;
    let card;
    if (!demo && !online) card = idleCard();
    else if (!c) card = idleCard();
    else card = M.active(c) && c.status !== "snoozed" ? actionCard(c) : summaryCard(c);
    document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
    document.title = (c && M.active(c) && c.status !== "snoozed" && !demo ? "● " : "") + title();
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
    if (document.hidden && "Notification" in window && Notification.permission === "granted") {
      try {
        const n = new Notification("HumanBell", {
          body: receipt
            ? t("AI 交回了结果。", "Your agent returned a result.")
            : t("有一件小事等你接手。", "One small action is waiting."),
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
      const before = M.focus(calls);
      const after = M.focus(snap.calls);
      const diff = snap.calls.map((c) => c.id + "." + c.revision).join("|");
      const gotResult =
        online && snap.calls.some((c) => c.receipt && calls.some((x) => x.id === c.id && !x.receipt));
      const incoming = !!online && after && before?.id !== after.id;
      const changed = force || !online || diff !== signature;
      skew = snap.now - realNow();
      online = true;
      signature = diff;
      calls = snap.calls;
      if (pinned && (!calls.some((c) => c.id === pinned) || after)) pinned = "";
      if (changed) render(!!incoming || !!gotResult || force);
      if (incoming || gotResult) {
        if (gotResult) {
          toast(t("收到结果，已放进接力记录。", "Result received. See history."));
          announce(true);
        } else announce();
      }
    } catch {
      if (revision !== ticket || demo) return;
      if (online !== false || force) {
        online = false;
        render();
        toast(t("收件箱已断开，正在尝试重连。", "Disconnected. Trying to reconnect."));
      }
    }
  }
  function resetScene(i = 0) {
    clearTimeout(demoTimer);
    demo = true;
    scene = i;
    ticket++;
    light = false;
    blocking = false;
    answering = false;
    sample = M.demoCall(scene, lang, realNow());
    for (const k of drafts.keys()) if (k.startsWith("demo-")) drafts.delete(k);
    render(true);
  }
  function fail(error) {
    const messages = {
      stale: t("这件事刚有变化，已重新同步。", "This call changed. Refreshed."),
      too_late: t("稍后会超过截止时间。", "That would go past expiry."),
      closed: t("这件事已经结束。", "This call is finished."),
      invalid: t("请检查回复内容。", "Please check the reply."),
      missing: t("记录不存在，可能已被删除。", "This record was removed."),
      busy: t("请先暂停或完成手头这件事。", "Pause or finish the active step first."),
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
        sample = M.advance(sample, event, now(), value);
        if (["reply", "block"].includes(event)) {
          const sent = sample;
          demoTimer = setTimeout(() => {
            if (sample === sent && demo) {
              sample = { ...sent, receipt: M.outcome(scene, lang, sent) };
              render(true);
            }
          }, 680);
        }
      } else {
        if (event === "clear") {
          await api("clear", { confirm: "clear-history" });
          pinned = "";
        } else {
          await api("act", { id: c.id, revision: c.revision, event, value, minutes: 10 });
          pinned = ["reply", "block", "decline"].includes(event) ? c.id : "";
        }
      }
      if (["forget", "reply", "block", "decline", "clear"].includes(event)) {
        for (const k of drafts.keys())
          if (event === "clear" || k.startsWith(c.id + ":")) drafts.delete(k);
      }
      if (event === "shrink" && demo && scene === 0 && light) {
        drafts.set(draftKey(sample), sample.tiny.options[0]);
      }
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
          ? t("本次已开启提示音和桌面通知。", "Sound and desktop alerts on for this session.")
          : t("已启用页内提示音，系统通知暂不可用。", "In-page sound on. Desktop alerts unavailable."),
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
      .forEach((el) => el.setAttribute("aria-pressed", String(el.textContent === a.value)));
  }

  root.addEventListener("input", (e) => {
    if (e.target.id === "answer") onInput(primary());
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
      if (demo) resetScene(scene);
      else render();
    } else if (act === "notify") await toggleAlerts();
    else if (act === "prompt") await copy(prompt());
    else if (act === "copy") await copy(c?.receipt);
    else if (act === "id") await copy(c?.id);
    else if (act === "refresh") await refresh(true);
    else if (act === "demo") resetScene();
    else if (act === "again") resetScene(scene);
    else if (act === "scene") {
      const index = Number(b.dataset.scene);
      if (scene !== index) resetScene(index);
    } else if (act === "leave" && !hosted) {
      demo = false;
      clearTimeout(demoTimer);
      blocking = false;
      answering = false;
      await refresh(true);
    } else if (act === "light" && demo) {
      light = !light;
      b.setAttribute("aria-pressed", String(light));
      $("#light-label").textContent = light ? t("模拟关灯", "Turn off") : t("模拟开灯", "Turn on");
      if (light && M.active(c) && c.status !== "snoozed" && !blocking) {
        if (!drafts.get(draftKey(c)))
          drafts.set(draftKey(c), c.mode === "tiny" ? c.tiny.options[0] : c.step.options[1]);
        answering = true;
        render();
        toast(t("灯亮了。确认你的观察再交回去。", "It lit up. Check your observation before sending."));
      }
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
      if (!a.value.trim()) {
        $("#feedback").textContent = t(
          "先选一个答案或写一句话。",
          "Choose an answer or write a short reply.",
        );
        a.focus();
        return;
      }
      await submit(blocking ? "block" : "reply", c, a.value.trim());
    } else if (act === "forget" || act === "clear") {
      confirming = act === "clear" ? "all" : c.id;
      historyOpen = true;
      render();
    } else if (act === "confirm-forget") await submit("forget", c);
    else if (act === "confirm-clear") await submit("clear", c || calls[0]);
    else if (["start", "snooze", "shrink", "decline", "wake"].includes(act)) await submit(act, c);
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
