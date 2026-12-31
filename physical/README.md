# Concert instruments

[Player](player.blood) is a native Blood synthesizer shared by [live MIDI](../app/midi_synth.blood) and [offline tracks](render.blood). The preparation worker allocates the voice bank before handing it to the audio producer. Each instrument and lane keeps a player across notes, rests and controller changes. The lane shows the written gate and strike velocity while the audio continues through release.

| Sound | Patch | Model |
|---|---:|---|
| `rt_grand_piano` | 25 | [Concert grand](piano.blood) with up to 32 ringing courses |
| `rt_trumpet` | 6 | [Coupled trumpet](brass.blood) |
| `rt_french_horn` | 7 | F and B♭ sides |
| `rt_trombone` | 8 | Slide and attachment |
| `rt_tuba` | 24 | Four valves |

The models derive from CHIMERAX revision `5c293aca716063d547a4a4eb0daf258ae4b52f3b`. The port reproduces selected DSP paths and does not produce identical samples. The piano models hammer contact, coupled unisons and dampers at 48 kHz. All courses excite a [shared soundboard](soundboard.blood) with 14 damped modes and six reflecting rim paths. The port simplifies bridge radiation and omits axial modes. The solo brass bank has 12 slots for overlapping attacks and release tails. The lip valve, bore and [bell](brass_bell.blood) run at 96 kHz with two samples averaged per output frame. Overlapping notes on the same partial move the tube and lips together while retaining bore pressure. Changes of register use a fresh attack. The port omits the original phrase performer and room processing.

[Envelope interpolation](envelopes.blood) reads the [fitted gains](envelope_data.blood) directly. Each of the two tables contains 18 keys × 3 velocities × 16 time points × 64 partial gains in row-major order. Each pair of hex digits represents one original unsigned byte. There are no waveforms or oscillator states in the tables.

| Fit input | SHA-256 of original NPY |
|---|---|
| keys3-envelope.npy | `c1e2d2dacc39c2f1159402e9b41306263fdba8c04f5b6c17ba5f14ba2051245c` |
| keys3-upper_envelope.npy | `f82472d6aa55e632c162d82f304ee8cf87a1ad14a58ae82d5860730efb553469` |

Run `blood test physical` for model output and the overlapping-note comparison. Run `blood test app -k "concert monitor"` to exercise sustain, panic and swapping back to a prepared bank.

Run [`make webclap`](../webclap/README.md) at the repository root to export these five players and the other 15 physical instruments as a collection and as individual WebAssembly plugins.
