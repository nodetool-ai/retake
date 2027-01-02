import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { ClapHost } from "@faustwave/webclap-host";
import { build } from "esbuild";

const require = createRequire(import.meta.url);
const output = new URL("../../build/webclap/", import.meta.url);
const keyboard = new URL("../../docs/webclap/", import.meta.url);
const plugin = readFileSync(new URL("Retake.wclap", output));
const source = readFileSync(new URL("Retake-source.zip", output));

// Build the selector from the actual factory, including the host-facing plugin IDs.
const physical = {
  "Piano & brass": { "grand-piano": 4, trumpet: 4, "french-horn": 4, trombone: 3, tuba: 2 },
  Strings: { violin: 4, cello: 3, "double-bass": 2 },
  "Winds & voice": {
    clarinet: 4,
    "tenor-sax": 3,
    "wood-flute": 5,
    shakuhachi: 4,
    ocarina: 5,
    "vocal-tract": 4,
  },
  Percussion: { marimba: 4, glockenspiel: 5, taiko: 2, gong: 2, "singing-bowl": 4, handpan: 3 },
};
const families = {
  ...physical,
  Bass: { moogx: 2, sh101: 2, tb303: 2, ms20: 2, bl1: 2, "bass-808": 2 },
  Synths: { prophetx: 4, junox: 4, fablesynth: 4, obxa: 4, jupiter8: 4, odyssey: 4 },
  Keys: { dxxx: 4, hammondx: 4, choirx: 4, grainy: 4, solina: 4, sampler: 4 },
};
// Only these instruments have a recording in the listening room.
const recorded = new Set([
  ...Object.values(physical).flatMap(Object.keys),
  "moogx", "prophetx", "junox", "dxxx", "hammondx", "fablesynth", "choirx", "grainy", "drumx",
]);

// Keep the pad order in sync with the kit's C3–B3 map in Blood.
const padNames = {
  bd: "Kick", kick: "Kick", bass: "Kick", bd_sub: "Sub kick", bd_punchy: "Punch",
  sd: "Snare", snare: "Snare", ghost: "Ghost", cp: "Clap", hc: "Clap", clap: "Clap",
  ch: "Closed hat", hat: "Closed hat", oh: "Open hat", hat_open: "Open hat",
  cy: "Cymbal", cb: "Cowbell", cr: "Crash", crash: "Crash", rd: "Ride", rs: "Rim", rim: "Rim",
  tom: "Tom", tom_low: "Low tom", tom_mid: "Mid tom", tom_high: "High tom",
  ht: "High tom", lt: "Low tom", mt: "Mid tom", tom2: "Tom 2", ma: "Maracas", cl: "Clave",
  maracas: "Maracas", tamb: "Tambourine", clave: "Clave", conga: "Conga",
  metal: "Metal", guiro: "Güiro", cabasa: "Cabasa", hat_tick: "Tick", hat_silk: "Silk",
  kick_knock: "Knock kick", kick_club: "Club kick", kick_felt: "Felt kick", kick_crush: "Crush kick",
  snare_break: "Break snare", snare_stack: "Stack snare", clap_pop: "Pop clap", clap_trap: "Trap clap",
  hat_trap: "Closed hat", hat_trap_open: "Open hat", hat_shaker: "Shaker",
};
const kits = new Map();
const kitSource = readFileSync(new URL("../kits.blood", import.meta.url), "utf8");
for (const [, slug, row] of kitSource.matchAll(/"kit_([a-z0-9]+)"\s*=>\s*\[([^\]]+)\]/g)) {
  const pads = Array.from(row.matchAll(/"rt_([a-z0-9_]+)"/g), ([, hit], i) => {
    // Machine-specific voices use a prefix, e.g. 808_bd or sdsv_tom_high.
    const name = padNames[hit] ?? padNames[hit.slice(hit.indexOf("_") + 1)];
    if (!name) throw new Error(`Missing pad label for ${hit}`);
    return { name, note: 48 + i };
  });
  if (pads.length !== 12) throw new Error(`Invalid pad count for ${slug}`);
  // Modern has four additional voices on the General MIDI keys below C3.
  if (slug === "modern") pads.push(
    { name: "Trap kick", note: 41 },
    { name: "Dust snare", note: 40 },
    { name: "Future kick", note: 43 },
    { name: "Future snare", note: 47 },
  );
  kits.set(slug, pads);
}
const host = ClapHost.of(new WebAssembly.Module(plugin));
const choices = host.plugins.map((id) => {
  const instance = host.another(id);
  const name = instance.descriptor.name.replace(/^Retake /, "");
  instance.destroy();
  const slug = id.split(".").at(-1);
  const pads = kits.get(slug);
  const family = pads
    ? "Drums"
    : Object.keys(families).find((key) => Object.hasOwn(families[key], slug));
  if (!family) throw new Error(`Missing demo register for ${id}`);
  const clip = recorded.has(slug) ? slug.replaceAll("-", "_") : undefined;
  return { name, id, family, octave: pads ? 3 : families[family][slug], pads, clip };
});
host.destroy();

// Embed one module so the page also runs directly from disk, with no server.
const bundle = await build({
  entryPoints: [require.resolve("@faustwave/webclap-host/worklet")],
  platform: "browser",
  target: "es2022",
  format: "esm",
  minify: true,
  bundle: true,
  write: false,
});
const pkg = dirname(require.resolve("@faustwave/webclap-host/package.json"));
const licenses =
  readFileSync(new URL("LICENSES.txt", output), "utf8") +
  "\nWebCLAP host\n\n" +
  readFileSync(join(pkg, "LICENSE"), "utf8");
const html = readFileSync(new URL("index.html", import.meta.url), "utf8")
  .replace("%%KEYBOARD_CSS%%", () => readFileSync(new URL("keyboard.css", keyboard), "utf8"))
  .replace("%%KEYBOARD_JS%%", () => readFileSync(new URL("keyboard.js", keyboard), "utf8"))
  .replace(/["']%%MODELS%%["']/, () => JSON.stringify(choices).replaceAll("<", "\\u003c"))
  .replace("%%WASM%%", plugin.toString("base64"))
  .replace("%%SOURCE%%", source.toString("base64"))
  .replace("%%CODE%%", Buffer.from(bundle.outputFiles[0].contents).toString("base64"))
  .replace("%%LICENSE%%", () => licenses.replaceAll("&", "&amp;").replaceAll("<", "&lt;"));
writeFileSync(new URL("Audition.html", output), html);
console.log("Built build/webclap/Audition.html");

// Keep generated website assets out of the source tree until make webclap-site.
const assets = new URL("../webclap-assets/", output);
mkdirSync(assets, { recursive: true });
writeFileSync(new URL("worklet.js", assets), bundle.outputFiles[0].contents);
writeFileSync(new URL("LICENSES.txt", assets), licenses);
writeFileSync(
  new URL("catalog.js", assets),
  "// Generated from Retake.wclap by make webclap-site.\nconst retakeInstruments = " +
    JSON.stringify(choices, null, 2) +
    ";\n",
);
