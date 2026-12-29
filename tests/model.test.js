const { test } = require("node:test");
const strict = require("node:assert/strict");
const M = require("../humanbell/web/model.js");

test("all briefs require a substantive outcome and keep progress distinct", () => {
  for (const lang of ["zh", "en"])
    for (let i = 0; i < M.scenes.length; i++) {
      const c = M.demoCall(i, lang, 30);
      strict.equal(c.kind, "activity");
      strict.ok(c.brief.length > 50);
      strict.deepEqual(c.step.options, []);
      strict.throws(() => M.advance(c, "reply", 32, "完成"), /need_outcome/);
      strict.throws(() => M.advance(c, "shrink", 32));
      const pending = M.advance(c, "waiting", 33, "Tomorrow at noon");
      strict.ok(M.active(pending));
      const help = M.advance(pending, "question", 35, "How do I follow up?");
      strict.equal(help.updates.length, 3);
      strict.equal(help.updates.at(-1).by, "agent");
      strict.equal(help.reply, "");
      strict.ok(M.active(help));
      const end = M.advance(help, "reply", 36, "Quote recorded on Friday");
      strict.ok(!M.active(end));
      strict.match(M.outcome(i, lang, end), /Friday/);
      strict.throws(() => M.advance(end, "start", 50));
    }
});
test("quoted equipment fees are counted separately and unknown charges stay unknown", () => {
  strict.match(M.budget("1200", "300", "zh"), /1500.*50/);
  strict.match(M.budget("1200", "0", "en"), /40 each/);
  strict.match(M.budget("1200", "", "zh"), /暂不计算/);
  strict.match(M.budget("0.1", "0.20", "en"), /0.30/);
  for (const bad of ["-1", "1.2.3", "5k", "Infinity", "35.444", "1e4"])
    strict.throws(() => M.budget("1", bad, "en"));
});
test("snooze retains the ongoing task", () => {
  const c = M.advance(M.demoCall(1, "en", 0), "start", 1);
  const pause = M.advance(c, "snooze", 5);
  strict.equal(pause.snoozed_until, 605);
  strict.equal(M.focus([pause]), undefined);
  strict.throws(() => M.advance(pause, "reply", 99, "No"));
  const back = M.advance(pause, "wake", 200);
  strict.equal(back.status, "started");
  strict.equal(M.advance(back, "decline", 205).status, "declined");
});
test("a soft timer never shows negative time", () => {
  strict.equal(M.formatTime(-9), "00:00");
  strict.equal(M.formatTime(59.8), "01:00");
  strict.equal(M.formatTime(523.7), "08:44");
});
