# Instrument guide

An instrument is a Blood function. It gets one note and returns the sound of that note.
The files are in `<song>/instruments/`. The list of sounds is in `<song>/instruments/band.blood`.
Run `blood guide` before you write Blood.

For ready-to-play IDs and genre pairings, start with the [preset guide](preset-guide.md). The [modern drum and 808 module](../instruments/modern.blood) separates fixed-pitch hits from gated bass notes.

For planned changes to the five hardware models, see the [component modelling plan](component-modelling.md).

## Contract

```blood
pub fn name(t: retake.engine.Trigger) -> retake.engine.Sound
```

Write `pub fn name(` at the start of a line. The engine finds that line for `events.json`.
Sample 0 is the onset. The sound must start in the first 10 ms (a slow pad is the exception).

| `Trigger` field | Meaning |
|---|---|
| `gate` | Seconds until release. Add your release time to the length |
| `hz` | One frequency per pitch. `t.frequency(fallback)` gives the first |
| `velocities` | Optional MIDI velocities (1–127) in pitch order. CHIMERAX and Cremona scale each key relative to the loudest key at the note's `gain` |
| `from_hz` | Glide start, or 0 |
| `gain` | The note `level` as a factor. Multiply the output by it |
| `vowel` | `a e i o u` |
| `seed` | Seed for `retake.engine.Rng.new`. Use no other random source |
| `beat` | Seconds per beat, for movement in tempo |
| `sound` | The sound name |

## Parts in `retake.engine`

- `Sound.new(seconds)`, `out.frames()`, `out.set(i, left, right)`
- `Osc {}`: `step(hz)` gives a phase (use `sine(phase)`), `saw(hz)`, `pulse(hz, width)`
- `Svf.new(cutoff, q)`, `set(cutoff, q)`, `run(x)` gives `.low .band .high`
- `Adsr { attack, decay, sustain, release }`: `at(seconds, gate)`
- `fall(seconds, tau)`: exponential decay
- `soft(x, drive)`: soft saturation
- `Rng.new(seed)`: `noise()` in -1..1, `unit()` in 0..1

The engine adds a 3 ms fade at the end of each note.
A sound with `mono: true` stops when the next note of its lane starts.

## Built-in NodeTool headless instruments (`retake.instruments`)

Every song built by Retake also has access to the pure-Blood headless instrument library `retake.instruments` (ported from NodeTool's non-physical-modeling VST instruments). Each module provides a `Patch` struct, factory presets, and a `play(t, patch)` function (or drum voice functions) that records parameter traces automatically:

- `retake.instruments.junox`: JUNO-X 60 (DCO saw/pulse/PWM/sub/noise, 4-mode HPF, 2x-oversampled IR3109 ZDF VCF, MN3009 BBD chorus) — e.g. `junox.play(t, junox.warm_strings())`, `poly_brass()`, `sub_bass()`, `synthwave_pluck()`, `dreamy_pad()`, `funky_clav()`, `rotary_organ()`, `acid_bass()`
- `retake.instruments.moogx`: MOOGX D (3 VCOs, CP3 mixer + overload feedback, 4x-oversampled ZDF 24 dB/oct ladder filter, dual ADS contours) — e.g. `moogx.play(t, moogx.funky_worm_bass())`, `lucky_man_lead()`, `sub_bass_1971()`, `cp3_overload_growl()`, `berlin_sequence()`, `acid_ladder()`, `filter_fm_bell()`
- `retake.instruments.prophetx`: PROPHET-X 5 (dual VCO with fractional-sample hard sync, Poly-Mod matrix, Rev 2 SSM2040 / Rev 3 CEM3320 ZDF filter) — e.g. `prophetx.play(t, prophetx.prophet_brass_78())`, `sync_lead()`, `warm_rev2_strings()`, `poly_mod_bell()`, `cem3320_pluck()`, `blade_swell()`, `punchy_synth_bass()`
- `retake.instruments.dxxx`: DXXX (6-operator DX7 FM synth, all 32 algorithms, 4-rate/4-level jump-start envelopes, YM3012 DAC) — e.g. `dxxx.play(t, dxxx.epiano1())`, `brass1()`, `bass1()`, `solid_fm_bass()`, `tubular_bells()`, `marimba()`, `clav1()`
- `retake.instruments.hammondx`: HammondX B-3 (91-tonewheel additive organ, 9 drawbars, foldback, harmonic percussion, key click, scanner vibrato/chorus, AO-28 tube preamp, Leslie 122 rotary) — e.g. `hammondx.play(t, hammondx.jimmy_jazz())`, `gospel_shout()`, `deep_purple_growl()`, `green_onions()`, `whiter_shade()`, `full_organ()`, `funky_click_stabs()`
- `retake.instruments.drumx`: DRUMX (modal + noise synthesized drums) — `drumx.kick(t, drumx.kick_acoustic())`, `kick_punchy_808()`, `snare(t, drumx.snare_maple())`, `snare_tight_funk()`, `clap(t, drumx.clap_studio())`, `tom(t, drumx.tom_floor())`, `tom_mid()`, `tom_high()`, `hat_closed(t, drumx.hat_closed_crisp())`, `hat_open(t, drumx.hat_open_wash())`, `crash(t, drumx.crash_bronze())`, `ride(t, drumx.ride_ping())`
- `retake.instruments.choirx`: CHOIRX (Rosenberg glottal source, Sundberg 6-vowel 2D formant plane, Auto-SATB, 5-formant parallel SVF bank, multi-singer ensemble; honors `t.vowel`) — e.g. `choirx.play(t, choirx.cathedral_satb_aah())`, `nordic_ooh()`, `epic_fortissimo()`, `solo_soprano()`, `gregorian_basses()`, `sacred_hum()`, `gothic_whisper()`
- `retake.instruments.grainy`: STRATA (deterministic procedural source bank, windowed grain cloud engine, harmonic halo, sub-osc, ZDF filter) — e.g. `grainy.play(t, grainy.nordic_horizon())`, `glass_cathedral()`, `submerged_monolith()`, `pharlight_choir()`, `felt_nocturne()`, `koto_rain()`
- `retake.instruments.fablesynth`: FableSynth WT-1 (dual morphing wavetable oscillators, 6 procedural tables × 16 frames × 11 FFT band-limited mip levels, up to 16 unison voices, all 10 warp modes including Hard Sync & cross-osc FM/AM/RM, sub + Kellet pink/white noise, dual ZDF SVF / Comb / Vowel filters with 11th-order HIIR 2x oversampled ADAA1 drive in Serial/Parallel/Split routing, 2 ADSRs, 2 LFOs, 4-slot mod matrix, optional post-voice Drive/Chorus/EQ) — use `fablesynth.play(t, preset)` standalone or precompute `Bank.new()` once on `Band` and call `fablesynth.play_bank(t, preset, bank)`. 25 presets including `drop_chord()` and `pop_saw()`. Other presets include `init()`, `velvet_pad()`, `acid_line()`, `crystal_pluck()`, `hyper_saw()`, `vowel_talk()`, `cathedral_bell()`, `neuro_wobble()`, `reese_bass()`, `power_fifths()`, `growl_bass()`, `future_chord()`, `screech_lead()`, `donk_stab()`, `harpsi_comb()`, `ghost_choir()`, `twin_sky()`, `talkbox_bass()`, `glass_morph()`, `blade_brass()`, `notch_sweep()`, `sync_lead()`, `fm_bell()`
- `retake.instruments.sampler`: Aphex-capable sample mangler & breakbeat slicer. Loads WAV files (`sampler.load(path)`, `sampler.Bank.load_dir(dir)`) or resamples any Retake `Sound` (`sampler.Sample.from_sound(sound)`). Supports Cubic Hermite / Linear / Zero-Order-Hold varispeed, equal-grid & transient onset slicing (`grid_slices`, `detect_slices`), `key_to_slice` breakbeat chopping, tempo sync (`sync_beats`), drill'n'bass accelerating/decelerating ratchets & razor-gated pitch/filter-ramped buzz rolls (`retrig_rate`, `retrig_accel`, `retrig_gate`, `retrig_pitch_step`, `retrig_filter_step`, `retrig_pos_step`, `retrig_reverse_alt`), `OneShot`/`Forward`/`PingPong`/shrinking audio-rate `MicroLoop`, independent Hann-windowed granular `stretch` & `freeze`, `tape_stop` brake, sample-phase FM, ring mod, tuned metallic comb resonator, bitcrush & sample-rate decimator, resonant multimode ZDF-SVF (LP/BP/HP/Notch), ADAA1/HardClip/Wavefold/AsymFuzz distortion, and stereo ping-pong slap delay (`slap_ms`, `slap_feedback`, `slap_mix`). Built-in `rt_sampler_*` presets: `rt_sampler_break`, `rt_sampler_drill`, `rt_sampler_bounce`, `rt_sampler_stretch`, `rt_sampler_brake`, `rt_sampler_glitch`, `rt_sampler_comb`, `rt_sampler_lofi`, plus Windowlicker-inspired `rt_sampler_wl_vocal`, `rt_sampler_wl_drill`, `rt_sampler_wl_brake`, `rt_sampler_wl_bubble`, `rt_sampler_wl_outro`. To load `<song>/samples/*.wav` in a song's `Band`, declare `pub fn load_band(song_dir: str) -> Band needs { std.sys.Fs } fails { retake.song.SongError }` in `instruments/band.blood`.

## `blood-sound` built-ins & direct `sounds` library

Retake includes `anomalyco/blood-sound` (`sounds` package) by default in both `retake.instruments` and every generated song workspace (`s/package.blood`). You can use it in two ways:

1. **Zero-code built-in IDs in `song.json`** (via [blood_sound.blood](../instruments/blood_sound.blood)):
   - `rt_bs_<id>` — all 114 studio/physical catalog instruments (pianos, horns, saxes, guitars, basses, bowed/plucked strings, woodwinds, mallets, organs, choirs, synths, hybrids, found objects). Built-in catalog lanes render whole-lane through `sounds.catalog_render(..., dry: true)` so pianos retain sustain pedal (`CC64`/`CC66`/`CC67`) and sympathetic string resonance, and horns/strings/woodwinds play legato phrases.
   - `rt_bs_section_<name>` — choose `strings`, `violins`, `violas`, `cellos`, `brass`, `horns`, `trumpets`, `low_brass`, `winds`, `flutes`, `clarinets`, `double_reeds` or `tutti`. The Orchestra panel divides the players among pitches in one chord event, with at least one player per pitch. Separate events each receive their own section. Set `players` (2–24), `stagger_ms`, `spread_cents`, `width`, `length` (gate multiplier), `dynamics` and `gain_db`. These settings are read at note onset. Each player renders a dry blood-sound instrument, so you can put the sections in a shared room with a send.
   - `rt_bs_drum_<style>_<piece>` — any of the 10 drum kit styles (`studio_tight`, `jazz_brush`, `jazz_stick`, `punchy_funk`, `electronic`, `cinematic`, `hyper_tight`, `orchestral`, `chamber_folk`, `metal`) × 41 `DrumPiece` names (`kick`, `snare`, `snare_ghost`, `rimshot`, `cross_stick`, `hat_closed`, `hat_half`, `hat_open`, `ride`, `brush_tap`, `brush_sweep`, `concert_bass`, `rope_snare`, `frame_drum`, `darbuka`, `gong`, etc.), rendered dry (`room: 0.0`).
   - `rt_bs_sfx_<id>` — any of the 143 procedural SFX presets (`whoosh`, `reverse_whoosh`, `sub_drop`, `ui_click`, `rain_window`, impacts, footsteps, cloth, mechanical, fire, ambience).
2. **Direct Blood calls inside `<song>/instruments/band.blood`:**
   - Use the Retake adapter helpers `retake.instruments.blood_sound.play_catalog(id, t)`, `play_drum(t, style, piece)`, and `play_sfx(t, id)` for automatic Retake headroom trim and pitch/level traces.
   - Or call `sounds.*` directly (`sounds.catalog_render`, `sounds.DrumKit`, `sounds.render_sfx_by_id`, `sounds.Timeline`, `sounds.Score`, `sounds.render_instrument_notes`) for custom parameters, custom drum tunings, or multi-event cues. Always pass `dry: true` (and `room: 0.0` on `DrumKitSpec`) so lanes stay dry for Retake's mixer, and keep lane peaks below `0.5` (`< 0.70` check limit).

**When to choose `blood-sound` vs Retake's built-in engines:** see [What to use when](preset-guide.md#what-to-use-when-retake-native-vs-blood-sound). In short: use Retake's 30 panel-backed synths/drum machines for electronic production and live UI knob editing; use `blood-sound` (`rt_bs_*`) by default for pianos, electric pianos (Rhodes/Wurlitzer), brass/saxes, guitars, acoustic/electric basses, ensemble strings, acoustic/jazz/orchestral drums, woodwinds, mallets, pipe organ, vocal sections, and procedural SFX; use Retake's CHIMERAX (`rt_trumpet`..`rt_tuba`, `rt_grand_piano`, `rt_shakuhachi`, `rt_taiko`/`rt_gong`) or Cremona (`rt_violin`, `rt_cello`, `rt_double_bass`) when you specifically want their coupled physical lip-valve / bow-string / soundboard models.

## Physical instruments

Choose an instrument in **Add Track**, or put its sound ID in a lane and use that ID on notes in the lane. Each module also exports a single-note renderer, for example `retake.instruments.violin.play(t)`. Solo tracks stop the preceding note at the next onset. The pitched percussion instruments follow the note frequency.

| Instrument and source | Sound ID | Track |
|---|---|---|
| [Concert Grand Piano](../physical/piano.blood) | `rt_grand_piano` | Polyphonic |
| [Solo Violin](../instruments/chimerax_violin.blood) | `rt_violin` | Solo |
| [Solo Cello](../instruments/chimerax_cello.blood) | `rt_cello` | Solo |
| [Double Bass](../instruments/cremona_double_bass.blood) | `rt_double_bass` | Solo |
| [Solo Trumpet](../physical/brass.blood) | `rt_trumpet` | Solo |
| [French Horn](../physical/brass.blood) | `rt_french_horn` | Solo |
| [Orchestral Trombone](../physical/brass.blood) | `rt_trombone` | Solo |
| [Orchestral Tuba](../physical/brass.blood) | `rt_tuba` | Solo |
| [Warm Clarinet](../instruments/chimerax_clarinet.blood) | `rt_clarinet` | Solo |
| [Tenor Saxophone](../instruments/chimerax_tenor_sax.blood) | `rt_tenor_sax` | Solo |
| [Concert Wood Flute](../instruments/chimerax_wood_flute.blood) | `rt_wood_flute` | Solo |
| [Shakuhachi Bamboo](../instruments/chimerax_shakuhachi.blood) | `rt_shakuhachi` | Solo |
| [Terracotta Ocarina](../instruments/chimerax_ocarina.blood) | `rt_ocarina` | Solo |
| [Choir Vocal Tract](../instruments/chimerax_vocal_tract.blood) | `rt_vocal_tract` | Polyphonic |
| [Concert Marimba](../instruments/chimerax_marimba.blood) | `rt_marimba` | Polyphonic |
| [Glockenspiel & Bells](../instruments/chimerax_glockenspiel.blood) | `rt_glockenspiel` | Polyphonic |
| [Taiko & Timpani](../instruments/chimerax_taiko.blood) | `rt_taiko` | Polyphonic |
| [Tibetan Gong](../instruments/chimerax_gong.blood) | `rt_gong` | Polyphonic |
| [Bowed Tibetan Bowl](../instruments/chimerax_singing_bowl.blood) | `rt_singing_bowl` | Polyphonic |
| [Handpan](../instruments/chimerax_handpan.blood) | `rt_handpan` | Polyphonic |

### Cremona bowed strings

The [Cremona player](../instruments/cremona.blood) drives [four coupled strings](../instruments/cremona_string.blood) at 192 kHz. A [stereo body](../instruments/cremona_body.blood) uses [208 resonances](../instruments/cremona_plate.blood) at 48 kHz. Solo Cello uses C2, G2, D3 and A3 with a scaled violin body. All three instruments follow recorded pitch bends.

Double Bass uses a slower bow attack and four strings tuned in fourths (E1, A1, D2, G2). Enter sounding pitches. Its live bank spans C1–C6 and starts preparing at C2.

Write a double stop as a single chord such as `"pitch": "D4 A4"`. Up to four pitches in one trigger share a bow and bridge. Additional pitches start a second player. Each new trigger starts with fresh physical state. Live monitoring plays prepared keys individually, so the shared bow between keys is audible in the render. Use lane effects for room sound. The port omits Cremona’s browser interface, ensemble, repertoire and recorded gestures.

### CHIMERAX instruments

The built-in grand piano and four brass tracks use [one CHIMERAX player per instrument and lane](../physical/README.md). Live MIDI and the generated song renderer share the same DSP. Sustaining a chord leaves the piano strings free to ring under the next attack. Overlap brass notes on the same partial for a connected valve change or trombone slide. Leave a gap for a fresh attack.

- The piano uses the fitted keys3 partial envelopes over MIDI 30–65. CC64 controls damper height, CC66 sostenuto and CC67 una corda.
- Trumpet, French horn, trombone and tuba use coupled lips and bore pressure at 2× oversampling. Use CC2 for breath, CC1 for vibrato and CC11 for expression.
- A song that declares its own sound with the same name keeps its own implementation. Direct calls to the single-note Blood modules or `play_builtin` use the independent note models. Use the built-in IDs directly in the lane for continuous state.

The other 12 CHIMERAX instruments synthesize each note independently in Blood. They use the original playing parameters, [resonance modes](../instruments/chimerax_modes.blood) and [vowel shapes](../instruments/chimerax_vocal_tract.blood). They omit the plugin’s shared soundboard, phrase performers, room simulation and master effects.

- [Clarinet and sax](../instruments/chimerax_reed.blood) use a moving reed with contact against the mouthpiece and a pressure-driven air jet. The sax adds a truncated cone, mouthpiece compliance and [four measured impedance modes per fingering](../instruments/chimerax_tenor_load.blood). The table covers MIDI 44–76 and uses the nearest endpoint outside that range.
- Flutes use a delayed jet and the ocarina uses a vessel resonance. Shakuhachi supports `from_hz`. Winds follow pitch bend. Retake applies CC11 expression once at the lane level.
- Struck percussion instruments apply a separate [velocity filter](../engine/strike.blood) to each key in live and rendered chords. Softer strikes damp higher frequencies. Recorded chords share one start, duration and level.
- The singing bowl follows recorded pitch bends up to two semitones in either direction.
- The vocal tract uses eight scattering sections. Set `vowel` to `a`, `e`, `i`, `o` or `u`.
- Bars, membranes, plates and shells use damped modes. The singing bowl sustains while held. The other percussion instruments ring out independently of gate length.

## Trace: show what drives the sound

The window draws each note from the values that the instrument records. Recording is part of an instrument.

    out.trace(name, unit, i, value)
    out.trace_note(k, name, unit, i, value)   // note k of a chord

- Call it in the sample loop, once per sample. The engine keeps one value each millisecond.
- Pass the same variable that the sound uses in that sample. Put the number in a `let` first. Never write a second formula for the picture.
- Write the name as a text literal. The engine finds that line for `curves.json`.
- `pitch` (Hz, after glide, vibrato and drops) sets the height of a note. Leave it out for a drum without a note.
- `level` (0 to 1, the envelope times `t.gain`) sets the thickness. Every instrument records it.
- `cutoff` (Hz) sets the shade.
- Then add what matters for this sound, the most important first: `wobble`, `vibrato`, `formant 1`, `noise`.

A trace never changes the audio. A sound without traces shows as a plain block.

## Rules

- Keep the output dry: no reverb, echo, pan automation, pump or limiter. The mixer does these.
- Keep state inside the function. A note knows nothing of other notes.
- Keep one lane below a peak of 0.5. The test fails at 0.7 per lane and 0.79 for the sum.
- Put a fixed low-pass on noise above 11 kHz. Harsh sound is a defect.

## Worked example: add a cowbell to the snare lane

1. Add this to `instruments/drums.blood`:

```blood
/// Two square-ish tones through a band-pass.
pub fn cowbell(t: retake.engine.Trigger) -> retake.engine.Sound {
    let out = retake.engine.Sound.new(0.3)
    let low = retake.engine.Osc {}
    let high = retake.engine.Osc {}
    let band = retake.engine.Svf.new(800.0, 2.0)
    for i in 0..out.frames() {
        let s = i.to_f64() / 48000.0
        let x = low.pulse(540.0, 0.5) + high.pulse(800.0, 0.5)
        let amp = retake.engine.fall(s, 0.08)
        let attack = std.f64.min(s / 0.001, 1.0)
        out.trace("level", "", i, amp * attack * t.gain)
        let y = band.run(x).band * amp * attack * 0.08 * t.gain
        out.set(i, y, y)
    }
    out
}
```

2. In `instruments/band.blood`, add to the list in `sounds`:

```blood
            info("cowbell", "drums", "cowbell", false),
```

3. In `instruments/band.blood`, add before the last `else` in `play`:

```blood
        else if t.sound == "cowbell" { cowbell(t) }
```

4. In `song.json`, add `"cowbell"` to the `sounds` of the `snare` lane.
5. Add a note to a pattern of that lane: `{ "at": "1.4.3", "len": 1, "sound": "cowbell" },`
6. Run these commands:

```sh
blood check songs/how-low-60s
blood test songs/how-low-60s
blood run --release song.how_low_60s.main -- songs/how-low-60s songs/how-low-60s/cache/001
```

To change an existing sound, edit only its function. All notes of that sound change.
