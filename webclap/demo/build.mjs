import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { ClapHost } from "@faustwave/webclap-host";
import { build } from "esbuild";

const require = createRequire(import.meta.url);
const output = new URL("../../build/webclap/", import.meta.url);
const plugin = readFileSync(new URL("Retake.wclap", output));

// Build the selector from the actual factory, including the host-facing plugin IDs.
const host = ClapHost.of(new WebAssembly.Module(plugin));
const choices = host.plugins.map((id) => {
  const instance = host.another(id);
  const name = instance.descriptor.name.replace(/^Retake /, "");
  instance.destroy();
  const octave = id.endsWith(".tuba") ? 2 : id.endsWith(".trombone") ? 3 : 4;
  return { name, id, octave };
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
  "\n" +
  readFileSync(join(pkg, "LICENSE"), "utf8");
const html = readFileSync(new URL("index.html", import.meta.url), "utf8")
  .replace(/["']%%MODELS%%["']/, () => JSON.stringify(choices).replaceAll("<", "\\u003c"))
  .replace("%%WASM%%", plugin.toString("base64"))
  .replace("%%CODE%%", Buffer.from(bundle.outputFiles[0].contents).toString("base64"))
  .replace("%%LICENSE%%", () => licenses);
writeFileSync(new URL("Audition.html", output), html);
console.log("Built build/webclap/Audition.html");
