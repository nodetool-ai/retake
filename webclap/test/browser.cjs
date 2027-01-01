const { chromium } = require("playwright");
const { pathToFileURL } = require("node:url");
const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { readFileSync } = require("node:fs");
const output = resolve(__dirname, "../../build/webclap");
const definitions = readFileSync(resolve(__dirname, "../models.inc"), "utf8");
const expected = Array.from(
  definitions.matchAll(/^MODEL\("([^"]+)", "([^"]+)", "([^"]+)"\)/gm),
  ([, slug, name, voice]) => [slug, name, voice.startsWith("kit_")],
);
(async () => {
  const browser = await chromium.launch({
    headless: true,
    args: ["--mute-audio", "--disable-background-networking"],
  });
  try {
    const page = await browser.newPage({
      offline: true,
      hasTouch: true,
      viewport: { width: 1180, height: 760 },
    });
    // Observe the signal at the browser's analyser without exposing player state.
    await page.addInitScript(() => {
      const read = AnalyserNode.prototype.getFloatTimeDomainData;
      AnalyserNode.prototype.getFloatTimeDomainData = function (data) {
        read.call(this, data);
        window.samples = data;
        window.peak = Math.max(window.peak || 0, ...data.map(Math.abs));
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
      retakeInstruments.map(({ name, family, id, pads }) => [
        name, family, id.split(".").at(-1), !!pads,
      ]),
    );
    assert.deepEqual(models.map(([name, , slug, kit]) => [slug, name, kit]), expected);
    assert.equal(new Set(models.map(([name]) => name)).size, expected.length);
    const button = (name) => page.getByRole("button", { name, exact: true });
    for (const [j, [label, family, slug, kit]] of models.entries()) {
      if (j && family !== models[j - 1][1]) await button(family).click();
      await button(label).click();
      assert.equal(await button(label).getAttribute("aria-pressed"), "true");
      assert.equal(await page.locator("#hold").isVisible(), !kit, label);
      assert.equal(await page.locator("#octave").isVisible(), !kit, label);
      const keys = slug === "modern" ? 16 : kit ? 12 : 13;
      assert.equal(await page.locator("#keyboard button:visible").count(), keys, label);
      // Separate activation time from the signal check. The first gesture starts
      // the engine, and the touch check below also exercises a tap during loading.
      const live = page.locator("#instrument-status.live");
      if (j) await live.waitFor({ timeout: 10000 });
      await page.evaluate(() => (window.peak = 0));
      await page.keyboard.down("a");
      if (!j) await live.waitFor({ timeout: 10000 });
      await page.waitForFunction(() => window.peak > 0.003, null, { timeout: 3500 }).catch((cause) => {
        throw new Error(`No audio from ${label}`, { cause });
      });
      const note = await page.evaluate(() => ({
        peak: window.peak,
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
      if (slug === "modern") {
        for (const key of "kolp") {
          await page.evaluate(() => (window.peak = 0));
          await page.keyboard.press(key);
          await page.waitForFunction(() => window.peak > 0.001, null, { timeout: 3000 });
          await page.keyboard.press("Escape");
          await page.waitForFunction(() => samples.every((x) => x === 0), null, { timeout: 3000 });
        }
      }
    }
    await page.setViewportSize({ width: 390, height: 720 });
    await button("Drums").click();
    await button("TR-808").click();
    await page.evaluate(() => (window.peak = 0));
    await page.locator("#keyboard .pad[aria-label=Cowbell]").tap();
    await page.waitForFunction(() => window.peak > 0.001, null, { timeout: 5000 });
    await page.locator("#keyboard .down").first().waitFor({ state: "detached", timeout: 1500 });
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => samples.every((x) => x === 0), null, { timeout: 3000 });
    for (const [name, family] of [...models].reverse()) {
      await button(family).click();
      await button(name).click();
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name);
      assert(
        await page
          .locator("#live-keys button:visible")
          .evaluateAll((buttons) => buttons.every((b) => b.scrollWidth <= b.clientWidth + 1)),
        name,
      );
    }
    await page.locator("#instrument-status.live").waitFor({ timeout: 10000 });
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
