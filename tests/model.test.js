const { test } = require("node:test");
const strict = require("node:assert/strict");
const M = require("../humanbell/web/model.js");

test("all languages and scenarios offer real smaller choices and a response", () => {
  for (const lang of ["zh", "en"]) {
    for (let i = 0; i < M.scenes.length; i++) {
      const call = M.demoCall(i, lang, 30);
      const tiny = M.advance(call, "shrink", 31);
      strict.ok(M.step(tiny).seconds < M.step(call).seconds);
      for (const c of [call, tiny]) {
        const started = M.advance(c, "start", 33);
        strict.equal(M.focus([c, started]), started);
        for (const option of [...M.step(c).options, "a free reply"]) {
          const end = M.advance(started, "reply", 34, option);
          strict.equal(end.reply, option);
          strict.ok(!M.active(end));
          strict.ok(M.outcome(i, lang, end).length > 10);
          strict.throws(() => M.advance(end, "start", 50));
        }
      }
    }
  }
});

test("a negative observation changes the draft", () => {
  const c = M.demoCall(0, "zh", 0);
  const r = M.advance(c, "reply", 4, "没亮");
  const receipt = M.outcome(0, "zh", r);
  strict.match(receipt, /没亮/);
  strict.doesNotMatch(receipt, /能亮|正常/);
  const tiny = M.advance(c, "shrink", 5);
  strict.match(M.outcome(0, "zh", M.advance(tiny, "reply", 6, "亮了，暖黄光")), /暂未确认/);
});

test("snooze, resume, decline, block", () => {
  const c = M.demoCall(1, "en", 0);
  const nap = M.advance(c, "snooze", 1);
  strict.equal(nap.snoozed_until, 601);
  strict.equal(M.focus([nap]), undefined);
  strict.throws(() => M.advance(nap, "reply", 100, "no"));
  const awake = M.advance(nap, "wake", 200);
  strict.equal(M.advance(awake, "decline", 210).status, "declined");
  strict.equal(M.advance(awake, "block", 210, "No time").status, "blocked");
  strict.throws(() => M.advance(c, "reply", 100, "  "));
});

test("a soft timer never shows negative time", () => {
  strict.equal(M.formatTime(-9), "00:00");
  strict.equal(M.formatTime(59.8), "01:00");
  strict.equal(M.formatTime(523.7), "08:44");
});
