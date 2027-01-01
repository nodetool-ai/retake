# Synth audition

From the repository root with Blood on PATH, run

```sh
uv run --with numpy --with scipy python audition/bench.py
```

Open `build/audition/index.html` in a browser. Keep the adjacent clip files with it.
For a shorter pass, append `moog`, `juno`, `tb303` or `bs` to the command. Use
`--out build/before` to keep a separate baseline. The report prints the sound ID,
bass, lead and hold loudness in LUFS, then the highest true peak in dBTP across all tests.

Choose two patches and a performance, then press Play. A and B switch between
synchronized loops with a short crossfade. Space starts or stops playback.
The level readouts always show the unadjusted dry synth. Matching uses the same
integrated loudness for both clips, targeting −22 LUFS or lower to keep at least
3 dB of sample headroom. The optional kick and hat are a separate timing reference.
The plot shows the mono sum relative to its own maximum over a 72 dB range.

## What to listen for

- Compare **Round Sub** and **Rubber Bass** with Bass line and the kick enabled.
  Check how much room each leaves for the kick. Turn matching off to check factory gain.
- Compare **Cream Lead** and **Glide Solo** with Lead line. The third lead trigger starts a fifth below its target. TB-303 follows an explicit
  starting pitch even with its slide switch off. In WebCLAP, overlapping keys glide
  on slide-enabled TB-303 patches.
- Try **Glass PWM** and **Inverse Pad** on Chord stress, then Hold. Listen for changes
  in stereo width as the envelope settles.
- Compare **Pin Drop** and **Long Arc** on Tone steps. Eight new notes move from
  12% to 82% of the panel range. Most patches step filter cutoff. The Studio
  patches without a cutoff step tone, tilt, fold, drive, brightness or grit instead.
- Check **Velocity** at MIDI velocities 32, 64, 96 and 120 with four gains and **Retrigger** with eight short gates.
  Five octaves spans MIDI 24 through 84. The octave jumps in the bass and lead
  phrases use MIDI velocity 116 to exercise the TB-303 accent circuit.

The renderer calls `play_builtin` for each trigger with a fixed seed at 48 kHz.
The Python stage sums tails and fades the last 20 ms of each excerpt. This isolates
the patch from song effects and mixer settings. It does not simulate live voice
stealing, continuous controller sweeps or stacked accent history. Chord stress
sends multiple pitches even to mono instruments, which may take only one pitch.
The page plays 16-bit stereo previews. Measurements use the floating-point renders.
Hardware correspondence requires separate reference captures.

## Native analysis

The default bank covers 93 sounds and 744 performances. **Compare closest hold** puts the
most similar sustained sound on the other side. This compares 62 blood-sound Ear
descriptors, standardized across the current bank, with equal weight per descriptor.
Treat the match as an audition suggestion. It can change when you change the bank.

**Analysis** downloads `analysis.json`. Each performance has a native
`sounds.verify` report including 4× true peak, integrated loudness, crest factor,
DC offset, stereo correlation, spectral bands, clicks and clipping. The review
limits are −22 ±6 LUFS and −1 dBTP, plus the library's signal checks. A short
pluck can be quiet by design. Check a warning in the context of the performance
before changing the patch. Matching uses the smaller gain needed to keep both
clips at least 3 dB below full scale at their measured true peaks.

The renderer also accepts arbitrary PCM WAVs. These commands need only Blood.

```sh
blood build --release retake.audition.main -o build/audition-render
build/audition-render analyze take.wav
build/audition-render describe take.wav
build/audition-render compare reference.wav take.wav
```

`describe` includes the 62 descriptors alongside the signal checks. For offline restoration, see [Repair a WAV](../references/repair.md).

The comparison reports level and attack differences, spectral error, detected
transitions, harmonic-to-noise coverage and an overall distance. Lower distance
means closer under the library's provisional calibration.

## Fit a patch to a reference

Use an isolated MIDI 48 note starting at frame zero with a 550 ms gate, in a
one-second 48 kHz WAV. The example creates that file from another preset.
Use fresh directories. The commands refuse to overwrite existing output files.

```sh
mkdir -p build/target build/trial
build/audition-render example rt_moog_rubber_bass build/target
build/audition-render fit rt_moog_bass build/target/reference.wav build/trial de \
  filter_cutoff filter_contour filter_emphasis f_env_decay
```

Choose `de` for differential evolution or `cma` for separable CMA-ES. Select
one to eight continuous controls using the names in the A/B table. Search runs
six generations of six candidates, seeded reproducibly. Candidates follow the
panel's linear or logarithmic taper. The objective adds 0.025 per dB of absolute
level mismatch to the pitched Ear distance and rejects nonfinite or clipped audio.

Listen to `factory.wav` and `candidate.wav`. The `params` array in `fit.json`
contains the best control values in physical units, or an empty list if no
candidate improved. The separate Pareto review checks whether aggregate gains
hide regressions in attack, spectral shape, tonality or harmonic-to-noise ratio.
The fit leaves songs and presets untouched. Check more notes and velocities before
adopting settings learned from one note.
