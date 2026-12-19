// Run with Node, playwright-core and Chromium. All portal traffic is intercepted.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright-core");
const assert = require("node:assert/strict");
const path = require("node:path");
const assets = path.join(__dirname, "../src/zirdeli/portal");
const target = "https://example.test/" + "a".repeat(160);
const runs = Array.from({length: 26}, (_, i) => ({
  name: "report_" + i, target: i === 1 ? "https://second.test/" : target, mode: "local", status: "done", requests: 2, errors: 1
}));
const client = {
  max_rps: 1, max_connections: 1, sent_headers: 1, completed: 0,
  cpu_percent: 5, rss_bytes: 2000000, bytes_sent_per_sec: 1000, bytes_recv_per_sec: 800,
  dropin: 0, dropout: 1, failures: {timeout: 1}
};
const report = {
  client_metrics: {...client, completed: 2, sent_headers: 2, peak_cpu_percent: 7},
  base_url: target,
  stress: {
    total_requests: 2, error_count: 1, duration_sec: 1.5, percentile_p95_ms: 12,
    status_code_distribution: {"200": 1, "503": 1},
    request_timeline: Array.from({length: 10000}, (_, i) => ({
      request_count: i === 3456 ? 10 : 1, error_count: i === 3456 ? 1 : 0
    }))
  }
};

async function verify(browser) {
  const page = await browser.newPage();
  const errors = [];
  let catalogs = 0;
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", route => {
    const url = new URL(route.request().url());
    const file = url.pathname;
    if (file === "/api/runs") {
      catalogs++;
      return route.fulfill({json: {version: "test", runs}});
    }
    if (file === "/api/runs/report_1") {
      return route.fulfill({json: {...report, base_url: "https://second.test/"}});
    }
    if (file === "/api/runs/report_0") return route.fulfill({json: report});
    if (["/", "/logo.svg", "/app.js", "/style.css"].includes(file)) {
      return route.fulfill({
        path: path.join(assets, file === "/" ? "index.html" : file),
        headers: {"Content-Security-Policy": "default-src 'self'"}
      });
    }
    errors.push("Unexpected request " + url);
    return route.abort();
  });
  await page.addInitScript(() => {
    const fetch = window.fetch;
    window.fetch = (url, options) => {
      if (url === "/stop") {
        if (options.headers["X-Run-Id"] !== "mock-id") return new Response(null, {status: 409});
        if (!window.stopAttempted) {
          window.stopAttempted = true;
          return new Response(null, {status: 503});
        }
        return Response.json({stopping: true});
      }
      if (url !== "/run") return fetch(url, options);
      window.requestBody = JSON.parse(options.body);
      return new Response(new ReadableStream({
        start(controller) {
          window.emit = event => {
            controller.enqueue(new TextEncoder().encode(JSON.stringify(event) + "\n"));
            if (event.done) controller.close();
          };
        }
      }), {headers: {"X-Run-Id": "mock-id"}});
    };
  });
  await page.goto("http://portal.test/");
  await page.fill("#url", target);
  await page.fill("#count", "2");
  await page.check("#consent");
  await page.click("#start");
  await page.waitForSelector("#view-live");
  assert.equal(catalogs, 0);
  const emit = event => page.evaluate(value => window.emit(value), event);
  assert.equal(await page.evaluate(() => window.requestBody.max_rps), 1);
  assert.ok(await page.isVisible("#stop"));
  await emit({telemetry: true, client_metrics: client});
  await page.waitForSelector("#monitor .tiles");
  assert.match(await page.textContent("#monitor"), /Zaman aşımı/);
  assert.match(await page.textContent("#monitor"), /1 KB\/s/);
  assert.equal(await page.locator("#chart rect").count(), 0);
  await emit({status: 200, ms: 10, live: {requests: 1, avg: 10, p95: 10, elapsed: 0.1}});
  await page.waitForSelector("#chart rect");
  await page.click("#clearLive");
  assert.equal(await page.locator(".graph rect, #log span").count(), 0);
  assert.ok(await page.isHidden("#monitor"));
  assert.equal(await page.textContent("#sent"), "—");
  await page.click("#nav-analysis");
  await page.waitForSelector("#analysisBody");
  await page.click("#clearAnalysis");
  assert.equal(await page.locator("#analysisBody *").count(), 0);
  await emit({status: 503, ms: 12, live: {requests: 2, avg: 11, errors: 1, elapsed: 1.1}});
  await page.waitForSelector("#analysisBody");
  await emit({done: true, requests: 2, errors: 1, avg: 11, report});
  await page.waitForSelector("#analysisChart");
  assert.equal(await page.locator("#analysisChart rect").count(), 500);
  assert.equal(await page.locator("#analysisChart rect.warn").getAttribute("height"), "130");
  await page.click("#nav-live");
  assert.equal(await page.textContent("#sent"), "2 / 2");
  assert.equal(await page.textContent("#p95Live"), "12 ms");
  assert.equal(await page.textContent("#elapsedLive"), "1,5 s");
  await page.click("#clearLive");
  await page.click("#nav-analysis");
  await page.waitForSelector("#analysisChart");
  await page.click("#clearAnalysis");
  await page.click("#en");
  await page.click("#nav-reports");
  await page.waitForSelector("#list tr");
  assert.equal(await page.locator("#list tr").count(), 25);
  await page.fill("#reportSearch", "second.test");
  assert.equal(await page.locator("#list tr").count(), 1);
  await page.fill("#reportSearch", "");
  await page.click("#next");
  assert.equal(await page.locator("#list tr").count(), 1);
  await page.click("#previous");
  await page.locator("#list button").first().click();
  await page.waitForSelector("#analysisChart");
  assert.equal(await page.inputValue("#reportPicker"), "report_0");
  await page.selectOption("#reportPicker", "report_1");
  await page.waitForFunction(() => document.querySelector(".meta strong").textContent.includes("second.test"));
  await page.selectOption("#reportPicker", "report_0");
  await page.waitForFunction(() => document.querySelector(".meta strong").textContent.includes("example.test"));
  await page.click("#clearAnalysis");
  await page.click("#nav-reports");
  assert.equal(await page.locator("#list a").count(), 75);
  await page.click("#nav-analysis");
  assert.ok(await page.isVisible("#analysisEmpty"));
  await page.click("#nav-live");
  assert.equal(await page.textContent("#state"), "Ready");
  assert.equal(await page.locator("#codes div").count(), 0);
  await page.click("#nav-test");
  assert.equal(await page.inputValue("#url"), target);
  assert.equal(await page.inputValue("#count"), "2");
  assert.equal(await page.textContent("#modeBadge"), "Sequential check");
  await page.click('input[value="high"]');
  assert.equal(await page.textContent("#modeBadge"), "Stress test");
  await page.fill("#maxRps", "2");
  await page.check("#consent");
  await page.click("#start");
  await page.waitForSelector("#stop");
  assert.equal(await page.evaluate(() => window.requestBody.max_rps), 2);
  await emit({requests: 2, errors: 0, elapsed: 1, rps: 2});
  await page.waitForSelector("#chart rect");
  await page.click("#clearLive");
  assert.equal(await page.textContent("#state"), "Running");
  assert.ok(await page.isEnabled("#stop"));
  await page.click("#stop");
  await page.waitForSelector("#stopError");
  assert.ok(await page.isEnabled("#stop"));
  await page.click("#stop");
  assert.equal(await page.textContent("#state"), "Stopping");
  await emit({done: true, requests: 2, errors: 1, avg: 11, stopped: "user", report});
  await page.waitForSelector("#log span");
  assert.equal(await page.textContent("#p95Live"), "12 ms");
  assert.ok(await page.isHidden("#stop"));
  assert.deepEqual(errors, []);
}

(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM});
  try {
    await verify(browser);
    console.log("Portal browser checks passed");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
