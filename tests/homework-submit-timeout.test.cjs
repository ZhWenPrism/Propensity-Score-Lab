const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../roxadustat/homework.js"), "utf8");

function harness(post) {
  const timers = new Map();
  let nextId = 0;
  const elements = new Map();
  const document = {getElementById(id) {
    if (!elements.has(id)) elements.set(id, {
      value: "Example", disabled: false, textContent: "",
      addEventListener() {}, scrollIntoView() {}
    });
    return elements.get(id);
  }};
  const state = {agency: "fda", decisions: {}, hw: {
    answers: {q1: {layers: ["evidence"], reason: "A complete explanation"}}
  }};
  const view = vm.runInNewContext(source + "\n({checkApi,submitHomework,hw})", {
    document, state, $: id => document.getElementById(id),
    confirm: () => true, save() {}, HOMEWORK: [{id: "q1"}],
    NDD_ANALYSES: [], DD_ANALYSES: [], AbortController,
    setTimeout(callback, delay) {
      const id = ++nextId;
      timers.set(id, {callback, delay});
      return id;
    },
    clearTimeout(id) {timers.delete(id);},
    fetch: async (url, options) => url === "api/health"
      ? {ok: true, json: async () => ({ok: true})}
      : post(options)
  });
  return {view, timers, document};
}

test("a stalled submission aborts and restores editable answers", async () => {
  let signal;
  const {view, timers, document} = harness(options => {
    signal = options.signal;
    return new Promise((resolve, reject) => {
      signal.addEventListener("abort", () => reject(new Error("aborted")), {once: true});
    });
  });
  await view.checkApi();
  const pending = view.submitHomework();
  const deadlines = [...timers.values()].filter(timer => timer.delay === 15000);
  assert.equal(deadlines.length, 1);
  deadlines[0].callback();
  await pending;
  assert.equal(signal.aborted, true);
  assert.equal(timers.size, 0);
  assert.equal(view.hw().submitted, false);
  assert.equal(view.hw().submittedAt, null);
  assert.equal(document.getElementById("hw-submit").disabled, false);
  assert.match(document.getElementById("hw-msg").textContent, /重试/);
});

test("a completed submission clears its deadline", async () => {
  let signal;
  const {view, timers} = harness(options => {
    signal = options.signal;
    return {ok: true, json: async () => ({ok: true})};
  });
  await view.checkApi();
  await view.submitHomework();
  assert.equal(timers.size, 0);
  assert.ok(signal instanceof AbortSignal);
  assert.equal(signal.aborted, false);
  assert.equal(view.hw().submitted, true);
  assert.equal(view.hw().online, true);
});

test("the deadline also covers a stalled response body", async () => {
  let bodyStarted;
  const started = new Promise(resolve => {bodyStarted = resolve;});
  const {view, timers, document} = harness(options => ({
    ok: true,
    json: () => new Promise((resolve, reject) => {
      bodyStarted();
      options.signal.addEventListener("abort", () => reject(new Error("body aborted")), {once: true});
    })
  }));
  await view.checkApi();
  const pending = view.submitHomework();
  await started;
  const deadline = [...timers.values()].find(timer => timer.delay === 15000);
  assert.ok(deadline);
  deadline.callback();
  await pending;
  assert.equal(timers.size, 0);
  assert.equal(view.hw().submitted, false);
  assert.equal(document.getElementById("hw-submit").disabled, false);
});
