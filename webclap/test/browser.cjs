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

    for (const [j, label] of [
      "Grand Piano",
      "Trumpet",
      "French Horn",
      "Trombone",
      "Tuba",
    ].entries()) {
      if (j) await page.getByRole("button", { name: label, exact: true }).click();
      await page.keyboard.down("a");
      await page.locator("#status.live").waitFor({ timeout: 5000 });
      await page.waitForFunction(() => samples.some((x) => Math.abs(x) > 0.003), null, {
        timeout: 3500,
      });
      const note = await page.evaluate(() => ({
        peak: Math.max(...samples.map(Math.abs)),
        sampleRate: ctx.sampleRate,
        title: document.querySelector("h1").textContent,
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
    await page.getByRole("button", { name: "Grand Piano", exact: true }).click();
    await page.locator("#status.live").waitFor({ timeout: 3000 });
    const note = page.locator("#keyboard button").first();
    await note.click({ delay: 80 });
    await page.waitForFunction(() => samples.some((x) => Math.abs(x) > 0.001), null, {
      timeout: 3000,
    });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.waitForFunction(() => held.size === 0, null, { timeout: 1500 });
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.locator("#download").click(),
    ]);
    assert.equal(download.suggestedFilename(), "Retake.wclap");
    assert(
      readFileSync(await download.path()).equals(readFileSync(resolve(output, "Retake.wclap"))),
    );
    assert.deepEqual(errors, []);
    console.log("Offline Chromium playback and plugin download passed.");
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
