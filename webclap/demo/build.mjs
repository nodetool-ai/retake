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
const families = {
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
const host = ClapHost.of(new WebAssembly.Module(plugin));
const choices = host.plugins.map((id) => {
  const instance = host.another(id);
  const name = instance.descriptor.name.replace(/^Retake /, "");
  instance.destroy();
  const slug = id.split(".").at(-1);
  const family = Object.keys(families).find((key) => Object.hasOwn(families[key], slug));
  if (!family) throw new Error(`Missing demo register for ${id}`);
  return { name, id, family, octave: families[family][slug] };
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
