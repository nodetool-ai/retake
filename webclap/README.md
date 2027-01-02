# Retake for WebCLAP

[Play live in your browser](https://nodetool-ai.github.io/retake/play.html) or open
**Audition.html** to play offline. In a [WebCLAP host](https://github.com/WebCLAP),
load **Retake.wclap** for all 51 named instruments and drum kits. If the host only
shows the piano, open a file from **individual/**, such as `Retake-violin.wclap`.
Use one of those two formats per host library because the same instrument keeps
its ID in both. Load **Retake-Presets.wclap** for the full factory of
self-contained Retake presets (described in **presets.json**); its preset IDs live
under `ai.nodetool.retake.preset.*` so it can be loaded alongside `Retake.wclap`
without colliding.

## Build from source

From the Retake repository root or the extracted `Retake-source` directory, run

```sh
make webclap
```

The named collection (`Retake.wclap`), all 51 single-entry plugins in `individual/`,
the self-contained preset factory (`Retake-Presets.wclap` and `presets.json`),
`LICENSES.txt` and `Retake-source.zip` go into `build/webclap/`. Keep those notices
and the matching source with the plugins when sharing them. For
[hosting by URL](https://github.com/WebCLAP#technical-description), serve the same
bytes as `Retake.wclap.wasm` with the MIME type `application/wasm`.

### Named instruments and drum kits

`Retake.wclap` exports all 51 entries in the stable factory order from
`webclap/models.inc` (38 pitched instruments and 13 drum kits). Each entry is also
linked as `individual/Retake-<slug>.wclap`.

| Instrument | Plugin ID | Retake sound |
|---|---|---|
| Grand Piano | `ai.nodetool.retake.grand-piano` | `rt_grand_piano` |
| Trumpet | `ai.nodetool.retake.trumpet` | `rt_trumpet` |
| French Horn | `ai.nodetool.retake.french-horn` | `rt_french_horn` |
| Trombone | `ai.nodetool.retake.trombone` | `rt_trombone` |
| Tuba | `ai.nodetool.retake.tuba` | `rt_tuba` |
| Solo Violin | `ai.nodetool.retake.violin` | `rt_violin` |
| Solo Cello | `ai.nodetool.retake.cello` | `rt_cello` |
| Double Bass | `ai.nodetool.retake.double-bass` | `rt_double_bass` |
| Warm Clarinet | `ai.nodetool.retake.clarinet` | `rt_clarinet` |
| Tenor Saxophone | `ai.nodetool.retake.tenor-sax` | `rt_tenor_sax` |
| Concert Wood Flute | `ai.nodetool.retake.wood-flute` | `rt_wood_flute` |
| Shakuhachi Bamboo | `ai.nodetool.retake.shakuhachi` | `rt_shakuhachi` |
| Terracotta Ocarina | `ai.nodetool.retake.ocarina` | `rt_ocarina` |
| Choir Vocal Tract | `ai.nodetool.retake.vocal-tract` | `rt_vocal_tract` |
| Concert Marimba | `ai.nodetool.retake.marimba` | `rt_marimba` |
| Glockenspiel & Bells | `ai.nodetool.retake.glockenspiel` | `rt_glockenspiel` |
| Taiko & Timpani | `ai.nodetool.retake.taiko` | `rt_taiko` |
| Tibetan Gong | `ai.nodetool.retake.gong` | `rt_gong` |
| Bowed Tibetan Bowl | `ai.nodetool.retake.singing-bowl` | `rt_singing_bowl` |
| Handpan | `ai.nodetool.retake.handpan` | `rt_handpan` |
| MOOGX D | `ai.nodetool.retake.moogx` | `rt_moog_bass` |
| PROPHET-X 5 | `ai.nodetool.retake.prophetx` | `rt_prophet_brass` |
| JUNO-X 60 | `ai.nodetool.retake.junox` | `rt_juno_strings` |
| DXXX | `ai.nodetool.retake.dxxx` | `rt_epiano` |
| HammondX B-3 | `ai.nodetool.retake.hammondx` | `rt_organ_jazz` |
| FableSynth WT-1 | `ai.nodetool.retake.fablesynth` | `rt_wt_crystal` |
| CHOIRX | `ai.nodetool.retake.choirx` | `rt_choir_aah` |
| STRATA | `ai.nodetool.retake.grainy` | `rt_strata_glass` |
| DRUMX | `ai.nodetool.retake.drumx` | `kit_drumx` |
| SH-101 | `ai.nodetool.retake.sh101` | `rt_sh101_acid_bass` |
| TB-303 | `ai.nodetool.retake.tb303` | `rt_tb303_acid_squelch` |
| MS-20 | `ai.nodetool.retake.ms20` | `rt_ms20_korg35_scream_bass` |
| OB-Xa | `ai.nodetool.retake.obxa` | `rt_obxa_jump_brass` |
| Jupiter-8 | `ai.nodetool.retake.jupiter8` | `rt_jupiter8_lush_strings` |
| Solina | `ai.nodetool.retake.solina` | `rt_solina_classic_ensemble_strings` |
| Odyssey | `ai.nodetool.retake.odyssey` | `rt_odyssey_funk_4035_lead` |
| BL-1 | `ai.nodetool.retake.bl1` | `rt_bl1_acid_line` |
| 808 Bass | `ai.nodetool.retake.bass-808` | `rt_bass_808` |
| Sampler | `ai.nodetool.retake.sampler` | `rt_sampler_stretch` |
| Modern Drums | `ai.nodetool.retake.modern` | `kit_modern` |
| TR-808 | `ai.nodetool.retake.tr808` | `kit_tr808` |
| TR-606 | `ai.nodetool.retake.tr606` | `kit_tr606` |
| TR-909 | `ai.nodetool.retake.tr909` | `kit_tr909` |
| CR-78 | `ai.nodetool.retake.cr78` | `kit_cr78` |
| DR-110 | `ai.nodetool.retake.dr110` | `kit_dr110` |
| KR-55 | `ai.nodetool.retake.kr55` | `kit_kr55` |
| SDS-V | `ai.nodetool.retake.sdsv` | `kit_sdsv` |
| LinnDrum | `ai.nodetool.retake.linndrum` | `kit_linndrum` |
| DMX | `ai.nodetool.retake.dmx` | `kit_dmx` |
| DrumTraks | `ai.nodetool.retake.drumtraks` | `kit_drumtraks` |
| Breakbeat | `ai.nodetool.retake.breakbeat` | `kit_breakbeat` |

### Self-contained presets (`Retake-Presets.wclap`)

`Retake-Presets.wclap` exports every self-contained preset registered in Retake's
Blood sound registry (`retake.instruments.builtin_sounds()`, excluding `rt_audio`
and any locally sample-backed presets). The list is generated dynamically from the
Blood registry during the build, so its exact count follows the workspace being
built.

Alongside the module, `build/webclap/presets.json` records every entry in factory
order as JSON objects with `id`, `name` and `sound` fields. Preset IDs use the
`ai.nodetool.retake.preset.*` namespace so they are unique and never collide with
the 51 named models.

## Setup

Use a POSIX shell, Make, Python 3, Blood 0.0.29, Clang with WebAssembly support
and LLVM LLD. Retake's [installer](https://github.com/nodetool-ai/retake/blob/main/docs/install.sh)
provides the Blood toolchain. The first build in the full repository uses Git
to fetch the workspace's locked dependencies. The source archive contains a
smaller, local-only Blood workspace that builds offline with these tools installed.

On Ubuntu 24.04, install `make clang-19 lld-19`. On macOS with Homebrew,
install [llvm](https://formulae.brew.sh/formula/llvm) and
[lld](https://formulae.brew.sh/formula/lld) and put their `bin` directories on `PATH`.
To select specific tools, run for example

```sh
BLOOD_CC=clang-19 WASM_LD=wasm-ld-19 make webclap
```

## Play and test

The demo, export, site and host-test targets use Node.js 22 and npm. Make installs
the pinned tools in `webclap/node_modules` on first use and whenever the lockfile
changes.

| Command | Result |
|---|---|
| `make webclap` | Builds `Retake.wclap`, 51 `individual/Retake-<slug>.wclap` plugins, `Retake-Presets.wclap`, `presets.json`, `LICENSES.txt` and `Retake-source.zip` in `build/webclap/`. |
| `make webclap-demo` | Builds offline `build/webclap/Audition.html` with the plugin and AudioWorklet host embedded. |
| `make webclap-export` | Creates `build/Retake-WebCLAP.zip` with the collection, 51 individual plugins, `Retake-Presets.wclap`, `presets.json`, offline demo (`Audition.html`), guide, licenses and source. |
| `make webclap-test` | Runs Blood unit tests and `node webclap/test/plugin.mjs` across all 51 named instruments (44.1, 48 and 96 kHz), all 51 singles (48 kHz), 148 distinct drum hits, every self-contained preset and the WebCLAP validator. |
| `make webclap-browser-test` | Checks offline Chromium playback across all 51 instruments, drum pads, note input, Stop, the mobile layout and downloads. |
| `make webclap-site` | Refreshes the static website assets, catalog, worklet and downloads in `docs/webclap/`. |
| `make webclap-site-test` | Serves and verifies the static site under `/retake/` in Chromium. |
| `make clap` | Builds native `build/clap/Retake.clap` (51 instruments) and `build/clap/Retake-Presets.clap` (all self-contained presets). |
| `make clap-test` | Runs the native C11 multi-threaded CLAP test suite across all 51 instruments (44.1/48/96 kHz), 8-thread DAW concurrency, and all self-contained presets. |
| `make vst3` | Wraps the native CLAP plugins into standalone `build/vst3/Retake.vst3` and `build/vst3/Retake-Presets.vst3` bundles via `clap-wrapper` (requires CMake, Ninja, C++17). |
| `make vst3-test` | Verifies VST3 bundle structure, class counts, and Steinberg's official VST3 `validator` checks. |
| `make webclap-local` | Optional local-only build for sample-backed preset banks into `build/webclap-local/` (kept out of public exports and Git). |
| `make webclap-local-test` | Verifies locally built preset banks in `build/webclap-local/` through the WebCLAP host. |
| `make webclap-all` | Runs the public export together with the optional local-only preset bank build. |

Open `Audition.html` in Chromium and click a key or pad, or press **A** to start
audio. Use **Esc** to stop all sound. The page works directly from disk. For the
optional browser and site tests, install the matching Chromium once after
`make webclap-demo` with `webclap/node_modules/.bin/playwright install chromium`.

## Website

The homepage and [full player](https://nodetool-ai.github.io/retake/play.html#violin)
share the keyboard and drum pads in `docs/webclap/keyboard.js` and `keyboard.css`
with the offline demo. The live pages fetch the audio engine on the first note.
Link to a specific instrument or kit with its plugin slug (using underscores in
place of hyphens), for example `play.html#tenor_sax` or `play.html#tr808`.

From the full repository, run `make webclap-site` to refresh the published Wasm,
worklet, catalog and downloads. Run `make webclap-site-test` with Chromium installed
to check the static site under `/retake/`. Commit the updated files in
`docs/webclap/` alongside changes to the instruments or player.

## How it works

Blood compiles the DSP engine and the C CLAP adapter together for
`wasm32-unknown-unknown`. Each `.wclap` module is self-contained and routes an
activated instrument to one of three synthesis paths:

* **20 direct physical models** — the 5 concert piano and brass instruments
  (`physical/`) plus 15 streaming Cremona bowed strings and CHIMERAX woodwind,
  vocal tract and percussion models.
* **17 streaming synth families** — MOOGX D, PROPHET-X 5, JUNO-X 60, DXXX,
  HammondX B-3, FableSynth WT-1, CHOIRX, STRATA, BL-1, SH-101, TB-303, MS-20,
  OB-Xa, Jupiter-8, Solina, Odyssey and 808 Bass. Each family allocates its voice
  pool and any shared immutable wavetables or grain banks at activation so the
  event and audio callbacks never allocate.
* **Activation-time KeyBank** — drum kits, one-shot percussion, the Sampler and
  other offline-rendered or sample-based presets render their zones into stereo
  buffers once at plugin activation (with smooth loop crossfades for sustained
  tones) and play them back lock-free during audio processing.

The named build (`Retake.wclap` and `individual/`) links a slim renderer that
includes only the drum, sampler and breakbeat renderers required by the 51 named
entries, keeping every single-entry plugin compact. `Retake-Presets.wclap` links
the full self-contained preset renderer so unrelated preset banks do not bloat the
named modules. `webclap/wasm-ld.sh` links the compiled engine against either a full
catalog or a single entry, and the demo reads names and IDs directly from the
resulting plugin factory.

Each instance has one note input, stereo float32 output and a saved, automatable
Level control. MIDI 1.0 and CLAP notes are supported. Each key belongs to its latest
strike. Use separate instances for independent pedals or expression. Per-note
expression and a plugin editor are outside this build. The keyboard and drum pads
live in the demo host.

* Brass, bowed strings, woodwinds and monophonic synth patches play solo. A new
  note fades the previous voice over 10 ms. Use multiple instances for double stops
  or chords.
* Choir Vocal Tract has 12 voices. CC 1 selects A, E, I, O or U for the next note.
* The six pitched percussion instruments have 16 voices each. Struck notes
  ring out naturally. Hold a Bowed Tibetan Bowl note to sustain the stroke.
* All 13 drum kits use one-shot playback: hits ignore note-off and ring to
  completion, and a closed hi-hat chokes any sounding open hi-hat over 5 ms. The
  browser shows one octave of labeled drum pads on C3–B3 (MIDI 48–59), while
  General MIDI drum keys below C3 (starting at C2 / MIDI 36, including extra hits
  in Modern Drums) also trigger kit voices.
* CC 7, 10 and 11 control volume, pan and expression. CC 64 and 66 control
  sustain and sostenuto. CC 71 and 74 adjust filter resonance and cutoff.
  CC 120, 121 and 123 reset or stop the sound. Pitch bend applies to pitched
  sustained voices.

### Real-time notes

At 48 kHz and full level, the adapter passes through the player's samples with
zero added latency. At other rates it uses a windowed sinc filter and reports
its delay to the host (30 frames at 44.1 kHz, 64 at 96 kHz).

* The Grand Piano can ring up to 32 courses, and polyphonic analog models such as
  Jupiter-8 carry significant per-voice DSP cost. Dense sustained chords on those
  models can exceed a browser's real-time audio budget on slower devices.
* FableSynth WT-1 updates pitch and filter parameters on 128-frame control
  boundaries, so a note release arriving mid-block can differ slightly from an
  offline render.
* Odyssey's live voice drives both oscillators from a single note.

## Licensing

* **Retake** — original code (including FableSynth WT-1, BL-1, and CHIMERAX) is
  licensed under the MIT license (`LICENSE`).
* **Cremona bowed strings** — Retake's streaming Blood port of
  [Cremona](https://github.com/georgi/violin/tree/4d498b1) is included in all
  modules under **AGPL-3.0-only** (`licenses/Cremona-AGPL-3.0.txt`).
* **CLAP headers and Blood runtime** — the adapter uses the required subset of the
  [CLAP 1.2.7 headers](https://github.com/free-audio/clap/tree/1.2.7/include/clap)
  in `webclap/vendor/clap` (MIT) and the Blood runtime notice in
  `webclap/vendor/blood-LICENSE.txt` (MIT).
* **WebCLAP demo host** — the demo and tests use
  [@faustwave/webclap-host](https://github.com/crafics/webclap-host). `Audition.html`
  embeds the host's license alongside the plugin notices and source.

`Retake-source.zip` and `LICENSES.txt` satisfy the source and license-notice
obligations for redistributed modules. Keep both with the plugins when sharing
them.
