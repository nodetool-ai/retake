import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { isDeepStrictEqual, parseArgs } from "node:util";
import { ClapHost, validate } from "@faustwave/webclap-host";

function loadModule(url) {
  const mod = new WebAssembly.Module(readFileSync(url));
  assert.deepEqual(WebAssembly.Module.imports(mod), []);
  const exports = WebAssembly.Module.exports(mod);
  assert.equal(exports.filter((e) => e.kind === "table").length, 1);
  for (const name of ["memory", "clap_entry", "malloc", "free"]) {
    assert(exports.some((e) => e.name === name), `missing WebCLAP export ${name}`);
  }
  return mod;
}

function checkDescriptor(plugin, id, name) {
  assert.equal(plugin.instanceDescriptorId(), id);
  assert.equal(plugin.descriptor.name, name);
  assert.equal(plugin.audioIn, 0);
  assert.equal(plugin.audioOut, 2);
  assert.equal(plugin.notePorts.length, 1);
  assert.equal(plugin.params[0].name, "Level");
}

const physicalKeys = {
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

function keyFor(sound) {
  if (sound.startsWith("kit_")) return 48;
  if (sound === "rt_bs_analog_drum_kit") return 36; // GM kick
  return /bass|_sc_b|_bl1_|_tb303_/.test(sound) ? 36 : 60;
}

const peak = (samples) => samples.reduce((m, x) => Math.max(m, Math.abs(x)), 0);
const on = (key, time = 0) => ({ type: "on", key, time, velocity: 0.8 });
const off = (key, time = 0) => ({ type: "off", key, time, velocity: 0 });
const midi = (time, ...data) => ({ type: "midi", time, data });

// The validator inspects the first entry in a factory. Also run it on
// each single file to cover every instrument.
async function checkModule(module, label) {
  const results = await validate(module);
  const failures = results.filter((r) => r.status === "failed" || r.status === "warning");
  const passed = results.filter((r) => r.status === "passed").length;
  const skipped = results.filter((r) => r.status === "skipped").length;
  console.log(`${label} validator passed ${passed}, skipped ${skipped}`);
  assert.deepEqual(failures, []);
  assert(passed > 0);
}

// Exercise the two drum octaves through CLAP, including additional
// articulations. Releasing a pad immediately must leave its one-shot intact.
function checkKit(plugin, block, reference, start) {
  const attacks = [];
  const label = plugin.descriptor.name;
  for (let key = 36; key < 60; key++) {
    plugin.reset();
    const hit = [new Float32Array(4096), new Float32Array(4096)];
    for (let i = 0; i < hit[0].length; i += block) {
      plugin.render(hit, i, Math.min(block, hit[0].length - i), i === 0 ? [on(key), off(key, 5)] : []);
    }
    for (const channel of hit) {
      const p = peak(channel);
      assert(p > 0.001 && p < 1, `${label} key ${key} peak ${p}`);
    }
    if (key === 48) {
      const held = reference.map((c) => c.slice(start, start + hit[0].length));
      assert(isDeepStrictEqual(hit, held), `${label} truncated the one-shot on note-off`);
    }
    if (!attacks.some((other) => isDeepStrictEqual(other, hit))) attacks.push(hit);
  }

  if (!plugin.descriptor.id.endsWith(".sdsv")) {
    // A closed hat mutes an open one in 5 ms. Stopping the closed hat
    // afterwards should leave no residual sound from the open hat.
    plugin.reset();
    plugin.process([on(46)]);
    plugin.process([on(42)]);
    plugin.process();
    const stopped = plugin.process([{ type: "choke", time: 0, key: 42 }]);
    for (const channel of stopped) assert.equal(peak(channel), 0, `${label} hat choke`);
  }
  return attacks.length;
}

function checkAudio(plugin, key, rate, { checkTail, checkPads } = {}) {
  const label = `${plugin.descriptor.id} at ${rate} Hz`;
  // Include a partial final block, an offset within the first block, and
  // blocks larger than the adapter's interleaving buffer.
  const block = rate === 96000 ? 511 : 128;
  const start = 37;
  plugin.activate(rate, block);
  const before = plugin.memoryBytes();
  assert.equal(plugin.latency(), rate === 48000 ? 0 : Math.ceil((32 * rate) / 48000));
  assert(plugin.startProcessing());
  // The cinematic swell reaches its peak after the first second.
  const swell = plugin.descriptor.id === "ai.nodetool.retake.preset.bs-swell";
  const frames = (swell ? 2 : 1) * rate + start;
  const output = [new Float32Array(frames), new Float32Array(frames)];
  for (let i = 0; i < frames; i += block) {
    plugin.render(output, i, Math.min(block, frames - i), i === 0 ? [on(key, start)] : []);
  }
  for (const channel of output) {
    assert.equal(peak(channel.subarray(0, start)), 0);
    const p = peak(channel);
    assert(p > 0.001 && p < 1, `${label} invalid output peak ${p}`);
  }
  // Drum hits and other one-shot samples may already have ended.
  const released = peak(plugin.process([off(key, 5)])[0]);
  assert(Number.isFinite(released) && (!checkTail || released > 0), `${label} release ${released}`);
  plugin.reset();
  assert.equal(peak(plugin.process()[0]), 0);

  let maximum = 0;
  for (let i = 0; i < (swell ? 2 * rate : rate / 4); i += block) {
    const [left] = plugin.process(i === 0 ? [midi(13, 0x91, key, 102)] : []);
    maximum = Math.max(maximum, peak(left));
  }
  assert(maximum > 0.001 && maximum < 1, `${label} MIDI peak ${maximum}`);
  const killed = plugin.process([midi(19, 0xb1, 120, 0)]);
  for (const channel of killed) assert.equal(peak(channel.subarray(19)), 0);
  const hits = checkPads ? checkKit(plugin, block, output, start) : 0;
  assert.equal(plugin.memoryBytes(), before, `${label} grew Wasm memory while playing`);
  plugin.stopProcessing();
  plugin.deactivate();
  return { output, hits };
}

// Each manifest is generated alongside the corresponding CLAP factory.
// Check the complete factory order and play every entry in the shared Wasm
// instance, exactly as a host would when switching between presets.
function checkBanks(dir, local) {
  const entries = JSON.parse(readFileSync(new URL("presets.json", dir), "utf8"));
  assert(entries.length > 0);
  assert.equal(new Set(entries.map((e) => e.id)).size, entries.length);
  const groups = Object.groupBy(entries, (e) => (local ? e.file : "Retake-Presets.wclap"));
  if (local) {
    const files = readdirSync(dir).filter((file) => /^Retake-.*\.wclap$/.test(file));
    assert.deepEqual(files.sort(), Object.keys(groups).sort());
  }
  for (const [file, presets] of Object.entries(groups)) {
    const host = ClapHost.of(loadModule(new URL(file, dir)));
    assert.deepEqual(host.plugins, presets.map((e) => e.id));
    for (const { id, name, sound } of presets) {
      const plugin = host.another(id);
      try {
        checkDescriptor(plugin, id, name);
        checkAudio(plugin, keyFor(sound), 48000);
      } catch (cause) {
        throw new Error(`${file} failed to play ${id} (${sound})`, { cause });
      } finally {
        plugin.destroy();
      }
    }
    host.destroy();
    console.log(`${file} passed all ${presets.length} presets at 48 kHz`);
  }
}

async function checkCollection(dir) {
  const catalog = readFileSync(new URL("../models.inc", import.meta.url), "utf8");
  const models = Array.from(
    catalog.matchAll(/^MODEL\("([^"]+)", "([^"]+)", "([^"]+)"\)/gm),
    ([, slug, name, sound]) => ({ slug, id: "ai.nodetool.retake." + slug, name: "Retake " + name, sound }),
  );
  const mod = loadModule(new URL("Retake.wclap", dir));
  const host = ClapHost.of(mod);
  assert.deepEqual(host.plugins, models.map((model) => model.id));
  const physical = Object.keys(physicalKeys);
  assert.deepEqual(models.slice(0, physical.length).map((model) => model.slug), physical);
  let hits = 0;
  for (const { id, slug, name, sound } of models) {
    const key = physicalKeys[slug] ?? keyFor(sound);
    const plugin = host.another(id);
    checkDescriptor(plugin, id, name);
    const checkTail = Object.hasOwn(physicalKeys, slug);
    const reference = checkAudio(plugin, key, 48000, { checkTail, checkPads: sound.startsWith("kit_") });
    hits += reference.hits;
    for (const rate of [44100, 96000]) checkAudio(plugin, key, rate, { checkTail });

    const single = loadModule(new URL(`individual/Retake-${slug}.wclap`, dir));
    const standalone = ClapHost.of(single);
    assert.deepEqual(standalone.plugins, [id]);
    checkDescriptor(standalone, id, name);
    const actual = checkAudio(standalone, key, 48000, { checkTail });
    assert.deepEqual(actual.output, reference.output, `audio mismatch for ${slug}`);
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
  assert.equal(hits, 148, "distinct one-shots across the drum kits");
  checkVoices(host);
  host.destroy();
  await checkModule(mod, "WebCLAP collection");
}

function checkVoices(host) {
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
}

const { values } = parseArgs({ options: { local: { type: "boolean" } } });
if (values.local) {
  checkBanks(new URL("../../build/webclap-local/", import.meta.url), true);
} else {
  const dir = new URL("../../build/webclap/", import.meta.url);
  await checkCollection(dir);
  checkBanks(dir, false);
}
