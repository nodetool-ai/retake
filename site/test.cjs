// Exercise the committed static site under the same prefix as both public hosts.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { createServer } = require("node:http");
const { extname, resolve, sep } = require("node:path");
const { chromium } = require("../webclap/node_modules/playwright");

const docs = resolve(__dirname, "../docs");
const definitions = readFileSync(resolve(__dirname, "../webclap/models.inc"), "utf8");
const expected = Array.from(
  definitions.matchAll(/^MODEL\("([^"]+)", "([^"]+)"/gm),
  ([, slug, name]) => [slug.replaceAll("-", "_"), name],
);
const types = {
  ".js": "text/javascript",
  ".css": "text/css",
  ".wasm": "application/wasm",
  ".html": "text/html",
  ".woff2": "font/woff2",
  ".svg": "image/svg+xml",
  ".m4a": "audio/mp4",
  ".mp3": "audio/mpeg",
  ".zip": "application/zip",
};
const server = createServer((request, response) => {
  const { pathname } = new URL(request.url, "http://localhost");
  const file = resolve(docs, pathname.slice("/retake/".length) || "index.html");
  if (pathname.startsWith("/retake/") && file.startsWith(docs + sep)) {
    try {
      const data = readFileSync(file);
      response.setHeader("Content-Type", types[extname(file)] || "application/octet-stream");
      response.end(data);
      return;
    } catch {
      /* Report missing assets to the browser. */
    }
  }
  response.writeHead(404).end();
});

async function test(browser, base) {
  const page = await browser.newPage({
    viewport: { width: 1366, height: 900 },
    hasTouch: true,
    reducedMotion: "reduce",
  });
  page.setDefaultTimeout(10000);
  const errors = [];
  const engines = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push(r.url());
    if (r.url().endsWith(".wasm")) engines.push(r.url());
  });
  await page.addInitScript(() => {
    const read = AnalyserNode.prototype.getFloatTimeDomainData;
    AnalyserNode.prototype.getFloatTimeDomainData = function (data) {
      read.call(this, data);
      window.peak = Math.max(...data.map(Math.abs));
      window.maxPeak = Math.max(window.maxPeak || 0, window.peak);
    };
  });
  const button = (name) => page.getByRole("button", { name, exact: true });
  const href = (selector) => page.locator(selector).evaluate((a) => a.href);
  const checkWidth = async () => {
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert(
      await page
        .locator("#live-keys button:visible")
        .evaluateAll((buttons) => buttons.every((b) => b.scrollWidth <= b.clientWidth + 1)),
    );
  };
  const playNote = async () => {
    await page.evaluate(() => (window.maxPeak = 0));
    await page.keyboard.down("a");
    await page.locator("#instrument-status.live").waitFor();
    await page.waitForFunction(() => window.maxPeak > 0.001 && window.maxPeak < 1);
    await page.keyboard.up("a");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => window.peak === 0);
  };

  await page.goto(base);
  await page.getByRole("link", { name: "Play live" }).click();
  await button("Strings").click();
  await button("Solo Cello").click();
  assert.equal(engines.length, 0, "Selecting an instrument should not load the audio engine");
  await playNote();
  assert.equal(engines.length, 1);
  await page.setViewportSize({ width: 320, height: 720 });
  await button("Percussion").click();
  await checkWidth();
  await button("Drums").click();
  await button("TR-909").click();
  await checkWidth();
  assert.equal(await href("#play-link"), base + "play.html#tr909");
  assert.equal(await href("#listen-link"), base + "instruments.html");
  await page.setViewportSize({ width: 1366, height: 900 });
  await button("Strings").click();
  await button("Solo Cello").click();
  await playNote();
  assert.equal(await href("#play-link"), base + "play.html#cello");
  await page.locator("#play-link").click();
  await page.waitForURL(base + "play.html#cello");
  assert.equal(await page.locator("#instrument-name").textContent(), "Solo Cello");
  await page.locator("#listen-link").click();
  await page.waitForURL(base + "instruments.html#cello");
  assert.equal(await page.locator("#track").textContent(), "Solo Cello");
  const clips = await page.locator(".clip").evaluateAll((nodes) => nodes.map((n) => n.dataset.key));
  assert.equal(clips.length, 29);
  const models = await page.evaluate(() =>
    retakeInstruments.map((m) => [m.id.split(".").at(-1).replaceAll("-", "_"), m.name]),
  );
  assert.deepEqual(models, expected);
  for (const key of clips) {
    await page.goto(base + "instruments.html#" + key);
    await page
      .locator('.clip[data-key="' + key + '"][aria-current="true"]')
      .waitFor({ state: "attached" });
    const link = page.locator("#play-instrument");
    assert.equal(await link.isVisible(), true, key);
    assert.equal(await link.getAttribute("href"), "play.html#" + key);
  }
  await page.goto(base + "instruments.html#tenor_sax");
  await page.locator("#play-instrument").click();
  await page.waitForURL(base + "play.html#tenor_sax");
  for (const [slug, name] of models) {
    await page.goto(base + "play.html#" + slug);
    await page.waitForFunction(
      (label) => document.querySelector("#instrument-name").textContent === label,
      name,
    );
    const hash = clips.includes(slug) ? "#" + slug : "";
    assert.equal(await href("#listen-link"), base + "instruments.html" + hash, name);
    await playNote();
  }
  assert.equal(engines.length, 2, "Switching instruments should reuse the loaded module");
  await page.setViewportSize({ width: 360, height: 740 });
  await button("Drums").tap();
  await button("DRUMX").tap();
  assert.equal(new URL(page.url()).hash, "#drumx");
  assert.equal(await href("#listen-link"), base + "instruments.html#drumx");
  await checkWidth();
  await page.evaluate(() => (window.maxPeak = 0));
  await page.locator("#keyboard .pad[aria-label=Snare]").tap();
  await page.waitForFunction(() => window.maxPeak > 0.001);
  await page.locator("#keyboard .down").first().waitFor({ state: "detached" });
  await button("Stop").tap();
  await page.waitForFunction(() => window.peak === 0);
  await button("Winds & voice").click();
  await button("Terracotta Ocarina").click();
  assert.equal(new URL(page.url()).hash, "#ocarina");
  const key = page.locator("#keyboard button").first();
  await key.tap();
  await page.waitForFunction(() => window.peak > 0.001);
  await page.locator("#keyboard .down").first().waitFor({ state: "detached" });
  await checkWidth();
  for (const [file, name] of [
    ["Retake.wclap.wasm", "Retake.wclap"],
    ["Retake-WebCLAP.zip", "Retake-WebCLAP.zip"],
    ["Retake-source.zip", "Retake-source.zip"],
  ]) {
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.locator('a[download][href$="' + file + '"]').click(),
    ]);
    assert.equal(download.suggestedFilename(), name);
    assert(
      readFileSync(await download.path()).equals(readFileSync(resolve(docs, "webclap", file))),
    );
  }
  assert.deepEqual(errors, []);
  console.log(
    `Website passed homepage playback, ${clips.length} listening room links, ${models.length} live instruments and downloads.`,
  );
}

(async () => {
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const browser = await chromium.launch({
    args: ["--mute-audio", "--disable-background-networking"],
  });
  try {
    await test(browser, "http://127.0.0.1:" + server.address().port + "/retake/");
  } finally {
    await browser.close();
  }
})()
  .catch((err) => {
    console.error(err);
    process.exitCode = 1;
  })
  .finally(() => server.close());
