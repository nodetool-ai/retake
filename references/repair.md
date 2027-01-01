# Repair a WAV offline

Build the audition tool from the project root. Pass one mode, an input WAV and a new output path.

```sh
blood build --release retake.audition.main -o build/audition-render
build/audition-render repair declip take.wav restored.wav
build/audition-render repair spoken interview.wav speech.wav
```

The command reads the whole recording into memory and refuses to overwrite an existing file. It accepts mono or stereo WAV with 16-, 24- or 32-bit integer samples or 32-bit float samples. It writes dithered stereo 24-bit PCM. Mono input is duplicated across channels. The encoder applies the same trim to both channels if a processed sample exceeds 0.999 in magnitude. It reports this gain on stderr. Keep the original file for its metadata and for listening comparisons.

## Stereo processing

These modes preserve the input rate and frame count. Use one at a time and listen at matched volume. Noise reduction can remove wanted low notes and transients.

| Mode | Use |
| --- | --- |
| `declip` | Reconstruct flattened peaks in overloaded audio |
| `decrackle` | Reduce short impulsive ticks |
| `dewind` | Reduce gusts and low-frequency wind noise |
| `level` | Ride uneven levels over time |
| `deharsh` | Soften vocal resonances |
| `room` | Tame boxy room resonances |
| `cymbal` | Reduce narrow cymbal peaks |
| `fizz` | Soften electric guitar fizz |
| `master` | Gently suppress resonances across a mix |

## Single-voice processing

These modes mix stereo to mono before processing. Use an isolated voice take with audible signal, 0.25 to 900 seconds long at 16 to 192 kHz. Rates outside 44.1 to 96 kHz are converted to 48 kHz. Output is dual mono with independent dither.

- `voice` applies light declicking and adaptive de-essing without a loudness target.
- `spoken` cleans dialogue and targets −16.1 LUFS.
- `warm` adds rumble filtering, compression and stronger sibilance control with the same loudness target.

For effects during playback, see [Studio FX](studio-fx.md).
