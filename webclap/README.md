# Retake for WebCLAP

From the repository root, run

```sh
make webclap
```

Load `build/webclap/Retake.wclap` in a [WebCLAP host](https://github.com/WebCLAP).
The file is a freestanding WebAssembly module with five instrument entries.
Keep `build/webclap/LICENSES.txt` alongside it when sharing the build.
For [hosting by URL](https://github.com/WebCLAP#technical-description), serve
the same bytes as `Retake.wclap.wasm` with the MIME type `application/wasm`.

| Instrument | Plugin ID | Retake sound |
|---|---|---|
| Grand Piano | `ai.nodetool.retake.grand-piano` | `rt_grand_piano` |
| Trumpet | `ai.nodetool.retake.trumpet` | `rt_trumpet` |
| French Horn | `ai.nodetool.retake.french-horn` | `rt_french_horn` |
| Trombone | `ai.nodetool.retake.trombone` | `rt_trombone` |
| Tuba | `ai.nodetool.retake.tuba` | `rt_tuba` |

## Setup

Use a POSIX shell, Make, Git, Blood 0.0.25, Clang with WebAssembly support and
LLVM LLD. Retake's [installer](../docs/install.sh) provides the Blood toolchain.
The first build runs `blood pkg fetch` for the workspace's locked dependencies.
After that, the plugin builds offline from the same cache. Node.js is optional.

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
| `make webclap-demo` | Builds `build/webclap/Audition.html` with the plugin and AudioWorklet host embedded. |
| `make webclap-test` | Runs Blood tests, renders all five entries in a WebCLAP host at 44.1, 48 and 96 kHz, and runs its validator. |
| `make webclap-browser-test` | Builds the demo and checks playback, note input, Stop and the downloaded plugin in headless Chromium. |

Open `Audition.html` in Chromium and click a key or press **A** to start audio.
Use **Esc** to stop all sound. The page works directly from disk. For the optional
browser test, install the matching Chromium once after `make webclap-demo` with
`webclap/node_modules/.bin/playwright install chromium`.

## How it works

Blood compiles [player.blood](player.blood), the [shared physical models](../physical/README.md)
and the [CLAP adapter](adapter.c) together for `wasm32-unknown-unknown`.
[The linker wrapper](wasm-ld.sh) exposes the CLAP entry point, allocator and
growable function table. The [demo builder](demo/build.mjs) reads instrument
names and IDs from the resulting plugin factory.

Each instance has one note input, stereo float32 output and a saved, automatable
Level control. MIDI 1.0 and CLAP notes are supported. Each key belongs to its latest
strike. MIDI controllers, pitch bend and pressure affect the whole instance.
Use separate instances for independent pedals or expression. Per-note expression
and a plugin editor are outside this build. The keyboard lives in the demo host.

At 48 kHz and full level, the adapter passes through the player's samples with
zero added latency. At other rates it uses a windowed sinc filter and reports
its delay to the host (30 frames at 44.1 kHz, 64 at 96 kHz). The piano can ring
up to 32 courses. Dense sustained chords can exceed the browser's real-time
audio budget on some devices.

The adapter uses the required subset of the [CLAP 1.2.7 headers](https://github.com/free-audio/clap/tree/1.2.7/include/clap)
in `vendor/clap`. The demo and tests use [@faustwave/webclap-host](https://github.com/crafics/webclap-host).
The demo embeds the host's license as well as the plugin notices.
