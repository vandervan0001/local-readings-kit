// Developer checks only. The dashboard itself has no Node.js dependency.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { chromium } = require("playwright-core");

const root = path.resolve(__dirname, "..");
const temp = fs.mkdtempSync(path.join(os.tmpdir(), "readings-"));
let server;

async function start(...args) {
  server = spawn(process.env.PYTHON || "python3", ["-B", "-m", "readings_kit", ...args],
    {cwd: root, stdio: ["ignore", "pipe", "inherit"]});
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Server startup timeout")), 15000);
    server.once("error", reject);
    server.once("exit", code => {
      clearTimeout(timer);
      reject(new Error("Server exited " + code));
    });
    let output = "";
    server.stdout.on("data", chunk => {
      output += chunk;
      const match = output.match(/http:\/\/127\.0\.0\.1:\d+\//);
      if (match) {
        clearTimeout(timer);
        resolve(match[0]);
      }
    });
  });
}

async function stop() {
  if (server?.pid && server.exitCode === null && !server.signalCode) {
    const exited = once(server, "exit");
    server.kill("SIGINT");
    await exited;
  }
}

async function check(browser) {
  const url = await start("demo", "--port", "0", "--db", path.join(temp, "demo.sqlite3"));
  const page = await browser.newPage({viewport: {width: 1200, height: 940}, timezoneId: "UTC"});
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.setDefaultTimeout(10000);
  const screenshot = async name => {
    if (process.env.SCREENSHOTS) {
      await page.screenshot({path: path.join(process.env.SCREENSHOTS, name + ".png"), fullPage: true});
    }
  };
  const exportLink = page.locator("#export");
  const chart = page.locator("#chart polyline").first();
  await page.goto(url);
  await chart.waitFor();
  assert.equal(await page.getByText("À jour", {exact: true}).count(), 3);
  assert.equal(await page.locator(".badge:not(.warn)").count(), 3);
  assert.equal(await page.evaluate(() => document.visibilityState), "visible");
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".cards")).display), "grid");
  await screenshot("fr");
  await page.selectOption("#language", "en");
  await page.getByText("Demo room · Temperature", {exact: true}).waitFor();
  await chart.waitFor();
  await screenshot("en");
  await page.reload();
  await page.getByRole("heading", {name: "Local readings"}).waitFor();
  await chart.waitFor();

  // Hold a real history request. The old CSV must become unavailable immediately.
  let release;
  const delayed = new Promise(resolve => { release = resolve; });
  await page.route("**/api/history?*", async route => {
    if (route.request().url().includes("metric=humidity")) await delayed;
    await route.continue();
  });
  await page.selectOption("#metric", "humidity");
  assert.equal(await exportLink.getAttribute("href"), null);
  assert.equal(await page.locator("#chart svg").count(), 0);
  await page.selectOption("#device", "outside");
  await page.selectOption("#period", "3600");
  await chart.waitFor();
  const late = page.waitForResponse(r => r.url().includes("metric=humidity"));
  release();
  await late;
  await page.unroute("**/api/history?*");
  const csvUrl = await exportLink.getAttribute("href");
  const params = new URL(csvUrl, url).searchParams;
  assert.equal(params.get("device"), "outside");
  assert.equal(params.get("end") - params.get("start"), 3600);
  const downloading = page.waitForEvent("download");
  await exportLink.click();
  const csv = fs.readFileSync(await (await downloading).path(), "utf8").trim().split(/\r?\n/);
  assert.equal(csv.shift(), "device,metric,timestamp_utc,value,source,unit");
  assert.ok(csv.length > 100 && csv.every(line => /^outside,temperature,.*?,simulated,°C$/.test(line)));
  console.log("FR/EN, selection race and CSV passed");

  await page.selectOption("#period", "custom");
  await page.fill("#start", "2020-01-02T00:00");
  await page.fill("#end", "2020-01-01T01:00");
  await page.click("#custom button");
  await page.getByText(/Choose a valid period/).waitFor();
  await page.setViewportSize({width: 320, height: 780});
  assert.equal(await page.locator("#chart").innerText(), "");
  assert.equal(await exportLink.getAttribute("href"), null);
  await page.fill("#start", "2020-01-01T00:00");
  await page.click("#custom button");
  await page.getByText("No readings in this period.").waitFor();
  await page.selectOption("#period", "604800");
  await chart.waitFor();
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await screenshot("mobile");

  await page.route("**/api/history?*", route => route.fulfill({status: 503, body: "Unavailable"}));
  await page.selectOption("#period", "86400");
  await page.getByText(/History unavailable/).waitFor();
  await page.setViewportSize({width: 375, height: 812});
  assert.equal(await exportLink.getAttribute("href"), null);
  assert.equal(await page.locator("#chart").innerText(), "");
  await page.unroute("**/api/history?*");

  await page.route("**/api/latest", async route => {
    const response = await route.fetch();
    const data = await response.json();
    data.readings = data.readings.slice(1);
    data.readings[0].ts = data.now - 91;
    await route.fulfill({json: data});
  });
  await page.evaluate(() => refresh());
  assert.equal(await page.getByText("Stale", {exact: true}).count(), 1);
  assert.equal(await page.getByText("Missing", {exact: true}).count(), 1);
  await page.unroute("**/api/latest");
  await stop();
  await page.evaluate(() => refresh());
  assert.equal(await page.locator(".badge.warn").count(), 3);
  assert.equal(await page.getByText("Offline", {exact: true}).count(), 3);
  assert.equal(await exportLink.getAttribute("href"), null);
  await page.setViewportSize({width: 390, height: 844});
  assert.equal(await page.locator("#chart").innerText(), "");
  console.log("Custom periods, mobile, missing, stale and offline states passed");

  const config = path.join(temp, "other.toml");
  const demo = fs.readFileSync(path.join(root, "readings_kit", "demo.toml"), "utf8");
  fs.writeFileSync(config, demo.replace("Demo room", "Another room"));
  await start("serve", "--config", config, "--db", path.join(temp, "other.sqlite3"), "--port", new URL(url).port);
  assert.equal((await page.request.get(new URL(csvUrl, url).href)).status(), 409);
  await page.evaluate(() => refresh());
  await page.getByText("Another room · Temperature", {exact: true}).waitFor();
  assert.equal(await page.locator(".badge:not(.warn)").count(), 3);
  assert.deepEqual(errors, []);
  console.log("Restart with reused device IDs and expired download passed");
}

(async () => {
  let browser;
  try {
    browser = await chromium.launch();
    await check(browser);
  } finally {
    await stop();
    await browser?.close();
    fs.rmSync(temp, {recursive: true, force: true});
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
