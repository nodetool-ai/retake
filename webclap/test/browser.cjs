const { chromium } = require("playwright");
const { pathToFileURL } = require("node:url");
const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { readFileSync } = require("node:fs");
const output = resolve(__dirname, "../../build/webclap");
(async () => {
  const browser = await chromium.launch({
    headless: true,
    args: ["--mute-audio", "--disable-background-networking"],
  });
  try {
    const page = await browser.newPage({ offline: true, viewport: { width: 1180, height: 760 } });
    // Observe the signal at the browser's analyser without exposing player state.
    await page.addInitScript(() => {
      const read = AnalyserNode.prototype.getFloatTimeDomainData;
      AnalyserNode.prototype.getFloatTimeDomainData = function (data) {
        read.call(this, data);
        window.samples = data;
        window.ctx = this.context;
      };
    });
    const errors = [];
    page.on("pageerror", (e) => {
      errors.push(e.message);
      console.log("error", e.message);
    });
    page.on("console", (m) => {
      if (m.type() === "error") {
        errors.push(m.text());
        console.log("console", m.text());
      }
    });
    await page.goto(pathToFileURL(resolve(output, "Audition.html")).href);

    const models = await page.evaluate(() =>
      retakeInstruments.map(({ name, family }) => [name, family]),
    );
    assert.equal(new Set(models.map(([name]) => name)).size, 20);
    const button = (name) => page.getByRole("button", { name, exact: true });
    for (const [j, [label, family]] of models.entries()) {
      if (j && family !== models[j - 1][1]) await button(family).click();
      await button(label).click();
      assert.equal(await button(label).getAttribute("aria-pressed"), "true");
      await page.keyboard.down("a");
      await page.locator("#instrument-status.live").waitFor({ timeout: 5000 });
      await page.waitForFunction(() => samples.some((x) => Math.abs(x) > 0.003), null, {
        timeout: 3500,
      });
      const note = await page.evaluate(() => ({
        peak: Math.max(...samples.map(Math.abs)),
        sampleRate: ctx.sampleRate,
        title: document.querySelector("#instrument-name").textContent,
        audio: ctx.state,
      }));
      console.log(`${label} at ${note.sampleRate} Hz, peak ${note.peak.toFixed(5)}`);
      assert.equal(note.title, label);
      assert.equal(note.audio, "running");
      assert(note.peak > 0.001 && note.peak < 1);
      if (!j) {
        await page.keyboard.down("d");
        await page.keyboard.down("g");
        assert.equal(await page.locator("#keyboard .down").count(), 3);
        await page.keyboard.up("g");
        await page.keyboard.up("d");
      }
      await page.keyboard.up("a");
      await page.locator("#keyboard .down").first().waitFor({ state: "detached", timeout: 1500 });
      await page.getByRole("button", { name: "Stop", exact: true }).click();
      await page.waitForFunction(() => samples.every((x) => x === 0), null, { timeout: 3000 });
    }
    await page.setViewportSize({ width: 390, height: 720 });
    for (const [name, family] of [...models].reverse()) {
      await button(family).click();
      await button(name).click();
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name);
    }
    await page.locator("#instrument-status.live").waitFor({ timeout: 3000 });
    const note = page.locator("#keyboard button").first();
    await note.click({ delay: 80 });
    await page.waitForFunction(() => samples.some((x) => Math.abs(x) > 0.001), null, {
      timeout: 3000,
    });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.locator("#keyboard .down").first().waitFor({ state: "detached", timeout: 1500 });
    for (const [id, file] of [
      ["download", "Retake.wclap"],
      ["source", "Retake-source.zip"],
      ["licenses", "LICENSES.txt"],
    ]) {
      const [download] = await Promise.all([
        page.waitForEvent("download"),
        page.locator("#" + id).click(),
      ]);
      assert.equal(download.suggestedFilename(), file);
      const data = readFileSync(await download.path());
      const expected = readFileSync(resolve(output, file));
      assert(data.subarray(0, expected.length).equals(expected));
      if (id !== "licenses") assert.equal(data.length, expected.length);
    }
    assert.deepEqual(errors, []);
    console.log("Offline Chromium playback and plugin download passed.");
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
