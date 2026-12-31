# Retake for WebCLAP

[Play live in your browser](https://nodetool-ai.github.io/retake/play.html) or open
**Audition.html** to play offline. In a [WebCLAP host](https://github.com/WebCLAP),
load **Retake.wclap** for all 20 instruments. If the host only shows the piano,
open a file from **individual/**, such as `Retake-violin.wclap`. Use one format
per host library because the same instrument keeps its ID in both.

## Build from source

From the Retake repository root or the extracted `Retake-source` directory, run

```sh
make webclap
```

The plugins, `LICENSES.txt` and `Retake-source.zip` go into `build/webclap/`.
Keep those notices and the matching source with the plugins when sharing them.
For [hosting by URL](https://github.com/WebCLAP#technical-description), serve
the same bytes as `Retake.wclap.wasm` with the MIME type `application/wasm`.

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

## Setup

Use a POSIX shell, Make, Python 3, Blood 0.0.25, Clang with WebAssembly support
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

The following targets use Node.js 22 and npm. Make installs the pinned tools
in `webclap/node_modules` on first use and whenever the lockfile changes.

| Command | Result |
|---|---|
| `make webclap-export` | Creates `build/Retake-WebCLAP.zip` with the collection, 20 individual plugins, offline demo, guide, licenses and source. |
| `make webclap-demo` | Builds `build/webclap/Audition.html` with the plugin and AudioWorklet host embedded. |
| `make webclap-test` | Compares audio with the Blood players, renders all 20 entries at 44.1, 48 and 96 kHz, compares the individual plugins at 48 kHz, and runs the WebCLAP validator. |
| `make webclap-browser-test` | Checks offline playback of every instrument, note input, Stop, the mobile layout and downloads in Chromium. |

Open `Audition.html` in Chromium and click a key or press **A** to start audio.
Use **Esc** to stop all sound. The page works directly from disk. For the optional
browser test, install the matching Chromium once after `make webclap-demo` with
`webclap/node_modules/.bin/playwright install chromium`.

## Website

The homepage and [full player](https://nodetool-ai.github.io/retake/play.html#violin)
share the keyboard in `docs/webclap/keyboard.js` and `keyboard.css` with the offline
demo. The live pages fetch the audio engine on the first note. Link to a specific
instrument with its sound ID minus the `rt_` prefix, for example `play.html#tenor_sax`.

From the full repository, run `make webclap-site` to refresh the published Wasm,
worklet, catalog and downloads. Run `make webclap-site-test` with Chromium installed
to check the static site under `/retake/`. Commit the updated files in
`docs/webclap/` alongside changes to the instruments or player.

## How it works

Blood compiles the piano and brass player, the other 15 streaming models and
the C adapter together for `wasm32-unknown-unknown`. Each module is self-contained.
`webclap/wasm-ld.sh` links the same compiled engine with either the full catalog
from `webclap/models.inc` or one entry. The demo reads names and IDs from the
resulting plugin factory.

Each instance has one note input, stereo float32 output and a saved, automatable
Level control. MIDI 1.0 and CLAP notes are supported. Each key belongs to its latest
strike. Use separate instances for independent pedals or expression. Per-note
expression and a plugin editor are outside this build. The keyboard lives in the demo host.

* Brass, bowed strings and woodwinds play solo. A new string or woodwind note
  fades the previous voice over 10 ms. Use multiple instances for double stops.
* Choir Vocal Tract has 12 voices. CC 1 selects A, E, I, O or U for the next note.
* The six pitched percussion instruments have 16 voices each. Struck notes
  ring out naturally. Hold a Bowed Tibetan Bowl note to sustain the stroke.
* CC 7, 10 and 11 control volume, pan and expression. CC 64 and 66 control
  sustain and sostenuto. CC 71 and 74 adjust filter resonance and cutoff.
  CC 120 and 123 stop the sound. Pitch bend applies to pitched sustained voices.

At 48 kHz and full level, the adapter passes through the player's samples with
zero added latency. At other rates it uses a windowed sinc filter and reports
its delay to the host (30 frames at 44.1 kHz, 64 at 96 kHz). The piano can ring
up to 32 courses. Dense sustained chords can exceed the browser's real-time
audio budget on some devices.

The adapter uses the required subset of the [CLAP 1.2.7 headers](https://github.com/free-audio/clap/tree/1.2.7/include/clap)
in `vendor/clap`. The demo and tests use [@faustwave/webclap-host](https://github.com/crafics/webclap-host).
The demo embeds the host's license as well as the plugin notices and source.

All modules include Retake's streaming Blood port of the
[Cremona bowed strings](https://github.com/georgi/violin/tree/4d498b1).
The port uses AGPL-3.0-only. See `licenses/Cremona-AGPL-3.0.txt` in the
source archive and `LICENSES.txt` in the export.
