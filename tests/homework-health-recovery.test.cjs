const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../roxadustat/homework.js"), "utf8");

function harness(fetch) {
  const elements = new Map();
  const document = {getElementById(id) {
    if (!elements.has(id)) elements.set(id, {
      value: "Example", textContent: "", disabled: false,
      addEventListener() {}, scrollIntoView() {}
    });
    return elements.get(id);
  }};
  const state = {agency: "fda", decisions: {}, hw: {
    answers: {q1: {layers: ["evidence"], reason: "A complete explanation"}}
  }};
  const view = vm.runInNewContext(source + "\n({checkApi,submitHomework,hw})", {
    document, state, $: id => document.getElementById(id), save() {},
    confirm: () => true, HOMEWORK: [{id: "q1"}], NDD_ANALYSES: [], DD_ANALYSES: [],
    fetch, AbortController, setTimeout, clearTimeout
  });
  return {view, document};
}

test("a recovered service leaves a failed submission editable", async () => {
  let healthCalls = 0;
  const {view, document} = harness(async url => {
    if (url === "api/health") {
      healthCalls++;
      return {ok: true, json: async () => ({ok: healthCalls > 1})};
    }
    return {ok: false};
  });
  await view.checkApi();
  await view.submitHomework();
  assert.equal(healthCalls, 2);
  assert.equal(view.hw().submitted, false);
  assert.equal(view.hw().submittedAt, null);
  assert.equal(document.getElementById("hw-submit").disabled, false);
  assert.match(document.getElementById("hw-msg").textContent, /重试/);
});

test("a known online service is retained after a failed POST", async () => {
  let healthCalls = 0;
  const {view, document} = harness(async url => {
    if (url === "api/health") {
      healthCalls++;
      return {ok: true, json: async () => ({ok: true})};
    }
    throw new Error("connection reset");
  });
  await view.checkApi();
  await view.submitHomework();
  assert.equal(healthCalls, 1);
  assert.equal(view.hw().submitted, false);
  assert.equal(document.getElementById("hw-submit").disabled, false);
});
