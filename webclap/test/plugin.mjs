import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { ClapHost, validate } from "@faustwave/webclap-host";

const outputDir = new URL("../../build/webclap/", import.meta.url);
const bytes = readFileSync(new URL("Retake.wclap", outputDir));
const mod = new WebAssembly.Module(bytes);
assert.deepEqual(WebAssembly.Module.imports(mod), []);
const exports = WebAssembly.Module.exports(mod);
assert.equal(exports.filter((e) => e.kind === "table").length, 1);
for (const name of ["memory", "clap_entry", "malloc", "free"]) {
  assert(
    exports.some((e) => e.name === name),
    `missing WebCLAP export ${name}`,
  );
}

const host = ClapHost.of(mod);
const keys = {
  "grand-piano": 60,
  trumpet: 60,
  "french-horn": 60,
  trombone: 48,
  tuba: 36,
  violin: 69,
  cello: 50,
  "double-bass": 36,
  clarinet: 60,
  "tenor-sax": 55,
  "wood-flute": 72,
  shakuhachi: 62,
  ocarina: 72,
  "vocal-tract": 60,
  marimba: 60,
  glockenspiel: 72,
  taiko: 36,
  gong: 43,
  "singing-bowl": 60,
  handpan: 50,
};
assert.deepEqual(
  host.plugins,
  Object.keys(keys).map((suffix) => "ai.nodetool.retake." + suffix),
);
const peak = (samples) => samples.reduce((m, x) => Math.max(m, Math.abs(x)), 0);
const on = (key, time = 0) => ({ type: "on", key, time, velocity: 0.8 });
const off = (key, time = 0) => ({ type: "off", key, time, velocity: 0 });
const midi = (time, ...data) => ({ type: "midi", time, data });

// The validator inspects the first entry in a factory. Also run it on
// each single file so the same checks cover every physical model.
async function checkModule(module, label) {
  const results = await validate(module);
  const failures = results.filter((r) => r.status === "failed" || r.status === "warning");
  const passed = results.filter((r) => r.status === "passed").length;
  const skipped = results.filter((r) => r.status === "skipped").length;
  console.log(`${label} validator passed ${passed}, skipped ${skipped}`);
  assert.deepEqual(failures, []);
  assert(passed > 0);
}

function checkAudio(plugin, key, rate) {
  // Include a partial final block, an offset within the first block, and
  // blocks larger than the adapter's interleaving buffer.
  const block = rate === 96000 ? 511 : 128;
  const start = 37;
  plugin.activate(rate, block);
  assert.equal(plugin.latency(), rate === 48000 ? 0 : Math.ceil((32 * rate) / 48000));
  assert(plugin.startProcessing());
  const before = plugin.memoryBytes();
  const output = [new Float32Array(rate + start), new Float32Array(rate + start)];
  for (let i = 0; i < rate + start; i += block) {
    plugin.render(output, i, Math.min(block, rate + start - i), i === 0 ? [on(key, start)] : []);
  }
  assert.equal(plugin.memoryBytes(), before, "Wasm memory grew while playing");
  for (const channel of output) {
    assert.equal(peak(channel.subarray(0, start)), 0);
    const p = peak(channel);
    assert(p > 0.001 && p < 1, `invalid output peak ${p}`);
  }
  assert(peak(plugin.process([off(key, 5)])[0]) > 0);
  plugin.reset();
  assert.equal(peak(plugin.process()[0]), 0);

  let maximum = 0;
  for (let i = 0; i < rate / 4; i += block) {
    const [left] = plugin.process(i === 0 ? [midi(13, 0x91, key, 102)] : []);
    maximum = Math.max(maximum, peak(left));
  }
  assert(maximum > 0.001 && maximum < 1);
  const killed = plugin.process([midi(19, 0xb1, 120, 0)]);
  for (const channel of killed) assert.equal(peak(channel.subarray(19)), 0);
  plugin.stopProcessing();
  plugin.deactivate();
  return output;
}

for (const id of host.plugins) {
  const slug = id.split(".").at(-1);
  const key = keys[slug];
  const plugin = host.another(id);
  assert.equal(plugin.instanceDescriptorId(), id);
  assert.equal(plugin.audioIn, 0);
  assert.equal(plugin.audioOut, 2);
  assert.equal(plugin.notePorts.length, 1);
  assert.equal(plugin.params[0].name, "Level");
  const reference = checkAudio(plugin, key, 48000);
  for (const rate of [44100, 96000]) checkAudio(plugin, key, rate);

  const single = new WebAssembly.Module(
    readFileSync(new URL(`individual/Retake-${slug}.wclap`, outputDir)),
  );
  assert.deepEqual(WebAssembly.Module.imports(single), []);
  const standalone = ClapHost.of(single);
  assert.deepEqual(standalone.plugins, [id]);
  assert.equal(standalone.descriptor.name, plugin.descriptor.name);
  assert.deepEqual(checkAudio(standalone, key, 48000), reference, `audio mismatch for ${slug}`);
  standalone.destroy();
  await checkModule(single, slug);

  // Force short writes and reads, then try restoring a truncated stream.
  plugin.flush([{ type: "param", id: 1, value: 35, time: 0 }]);
  assert.equal(plugin.value(1), 35);
  plugin.streamChunk = 3;
  const saved = plugin.saveState();
  const other = host.another(id);
  other.streamChunk = 2;
  assert.equal(other.loadState(saved.subarray(0, 7)), false);
  assert.equal(other.value(1), 100);
  assert(other.loadState(saved));
  assert.equal(other.value(1), 35);
  other.destroy();
  console.log(
    `${plugin.descriptor.name} passed at 44.1, 48 and 96 kHz and matched its single file`,
  );
  plugin.destroy();
}

// Two pianos share one Wasm module. Only the first has its pedal down.
const other = host.another();
for (const piano of [host, other]) {
  piano.activate(48000, 128);
  assert(piano.startProcessing());
}
let released = 0,
  sustained = 0;
for (let i = 0; i < 600; i++) {
  const notes = i === 0 ? [on(52)] : i === 30 ? [off(52)] : [];
  const [a] = host.process(i === 0 ? [midi(0, 0xb0, 64, 127), ...notes] : notes);
  const [b] = other.process(notes);
  if (i >= 500) {
    sustained = Math.max(sustained, peak(a));
    released = Math.max(released, peak(b));
  }
}
assert(sustained > 0.001 && released < 0.0001);

// The most recent strike owns a key. A late release, even with a wildcard
// key, must match that strike's note ID and channel.
host.reset();
other.reset();
for (let i = 0; i < 80; i++) {
  const events = [];
  if (i === 0) events.push({ ...on(60), noteId: 7, channel: 2 });
  if (i === 8) events.push({ ...on(60), noteId: 8, channel: 2 });
  const [reference] = other.process(events);
  if (i === 16) events.push({ ...off(60), noteId: 7, channel: 2 });
  if (i === 20) events.push({ ...off(-1), channel: 3 });
  const [actual] = host.process(events);
  assert.deepEqual(actual, reference, "stale note-off released a newer strike");
}

// Start an automated fade midway through a block. Earlier samples must
// remain untouched, and the fader must settle to actual silence.
const [unscaled] = other.process();
const [fading] = host.process([{ type: "param", time: 64, id: 1, value: 0 }]);
assert.deepEqual(fading.subarray(0, 64), unscaled.subarray(0, 64));
assert(peak(fading.subarray(64)) < peak(unscaled.subarray(64)));
for (let i = 0; i < 32; i++) host.process();
assert.equal(peak(host.process()[0]), 0);
other.destroy();

// A choke must stop a held voice even with sustain down. Brass has no
// soundboard, so the exact sample where the voice stops is observable.
const horn = host.another("ai.nodetool.retake.trumpet");
horn.activate(48000, 128);
assert(horn.startProcessing());
horn.process([midi(0, 0xb0, 64, 127), { ...on(60), noteId: 12 }]);
for (let i = 0; i < 80; i++) horn.process();
const [cut] = horn.process([{ type: "choke", time: 48, key: 60, noteId: 12 }]);
assert(peak(cut.subarray(0, 48)) > 0.001);
assert.equal(peak(cut.subarray(48)), 0);
horn.destroy();

// After the solo player's short overlap, choking the new note leaves
// silence. Polyphonic players must keep the original note sounding.
for (const slug of ["cello", "clarinet", "shakuhachi", "vocal-tract", "marimba", "singing-bowl"]) {
  const instrument = host.another("ai.nodetool.retake." + slug);
  instrument.activate(48000, 128);
  assert(instrument.startProcessing());
  instrument.process([on(60)]);
  for (let i = 0; i < 80; i++) instrument.process();
  instrument.process([on(67)]);
  for (let i = 0; i < 5; i++) instrument.process();
  const [remaining] = instrument.process([{ type: "choke", time: 0, key: 67 }]);
  const polyphonic = ["vocal-tract", "marimba", "singing-bowl"].includes(slug);
  assert.equal(peak(remaining) > 0.0001, polyphonic, `wrong voice allocation for ${slug}`);
  const [stopped] = instrument.process([{ type: "choke", time: 0, key: 60 }]);
  assert.equal(peak(stopped), 0);
  instrument.destroy();
}
host.destroy();

await checkModule(bytes, "WebCLAP collection");
