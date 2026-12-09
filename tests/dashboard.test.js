const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const script = fs.readFileSync(path.join(__dirname, "../assets/app.js"), "utf8");
const checkedAt = "2026-12-08T18:00:00Z";
const offer = {sku: "NVGFT590", verified: true, status: "in_stock", price_usd: 1999, currency: "USD"};

async function dashboard(live, snapshot) {
  let now = Date.parse(checkedAt);
  let start;
  const timers = [];
  const elements = new Map();
  const element = (id) => {
    if (!elements.has(id)) elements.set(id, {
      classList: {add() {}, remove() {}, toggle() {}}, querySelectorAll: () => [],
      addEventListener() {}, appendChild() {}, setAttribute() {},
    });
    return elements.get(id);
  };
  const context = {
    Date: class extends Date { static now() { return now; } },
    Intl, AbortController, setInterval() {}, clearTimeout() {},
    setTimeout(fn, delay) { timers.push({fn, delay}); },
    document: {
      addEventListener(event, fn) { if (event === "DOMContentLoaded") start = fn; },
      getElementById: element, querySelector: element, querySelectorAll: () => [],
      createDocumentFragment: () => element("fragment"), createElement: () => element("child"),
    },
    async fetch(url) {
      const payload = url.endsWith("/api/check") ? live : url.endsWith("status") || url.endsWith(".json")
        ? snapshot : {rows: [{date: "2026-12-10", weekday: "Thursday", v3_daily_prob: 1}]};
      if (!payload) throw Error("unreachable");
      return {ok: true, json: async () => payload};
    },
  };
  vm.runInNewContext(script, context);
  start();
  await new Promise(setImmediate);
  return {
    read: id => element(id).textContent,
    expire() { now += 120000; timers.find(t => t.delay === 120000)?.fn(); },
  };
}

test("fresh verified observation drives the badge and expires in an open tab", async () => {
  const page = await dashboard({checked_at: checkedAt, nvidia: offer, best_buy: {status: "unknown"}});
  assert.equal(page.read("nv-status"), "In Stock");
  page.expire();
  assert.equal(page.read("nv-status"), "Unknown");
  assert.doesNotMatch(page.read("banner-title"), /In Stock/);
});

test("snapshot, forecast, legacy flags and invalid live offers cannot trigger the badge", async () => {
  const snapshot = {last_checked: checkedAt, nvidia: "in_stock", best_buy: "unknown", price_nvidia_usd: 1999};
  for (const live of [null, snapshot, {checked_at: checkedAt, nvidia: {...offer, verified: false}},
    {checked_at: checkedAt, nvidia: {...offer, price_usd: null}},
    {checked_at: checkedAt, nvidia: {...offer, sku: "NVGFT580"}},
    {checked_at: "2026-12-07T06:16:22Z", nvidia: offer}, {nvidia: offer}]) {
    const page = await dashboard(live && {best_buy: "unknown", ...live}, snapshot);
    assert.equal(page.read("nv-status"), "Unknown");
    assert.doesNotMatch(page.read("banner-title"), /In Stock/);
    if (!live) assert.match(page.read("api-source"), /snapshot/i);
  }
});

test("marketplace alerts require the direct seller and report its observed price", async () => {
  for (const [key, id, name, sku] of [
    ["newegg", "ne", "Newegg", "1FT-0004-008V4"], ["walmart", "wm", "Walmart", "15176552726"],
  ]) {
    for (const [seller, price, expected] of [[name, 1999, "In Stock"], [name, 1999.99, "In Stock"],
      ["Marketplace seller", 1999, "Unknown"], [name, 2999, "Unknown"]]) {
      const page = await dashboard({checked_at: checkedAt, nvidia: "unknown", best_buy: "unknown",
        [key]: {...offer, sku, seller, price_usd: price}});
      assert.equal(page.read(id + "-status"), expected);
      if (expected === "In Stock") assert.ok(page.read("banner-title").includes(name));
    }
  }
});
