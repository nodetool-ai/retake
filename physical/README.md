# Concert instruments

[Player](player.blood) is a native Blood synthesizer shared by [live MIDI](../app/midi_synth.blood) and [offline tracks](render.blood). The preparation worker allocates the voice bank before handing it to the audio producer. Each instrument and lane keeps a player across notes, rests and controller changes. The lane shows the written gate and strike velocity while the audio continues through release.

| Sound | Patch | Model |
|---|---:|---|
| `rt_grand_piano` | 25 | [Concert grand](piano.blood) with up to 32 ringing courses |
| `rt_trumpet` | 6 | [Coupled trumpet](brass.blood) |
| `rt_french_horn` | 7 | F and B♭ sides |
| `rt_trombone` | 8 | Slide and attachment |
| `rt_tuba` | 24 | Four valves |

The models derive from CHIMERAX revision `5c293aca716063d547a4a4eb0daf258ae4b52f3b`. The port reproduces selected DSP paths and does not produce identical samples.

The piano models hammer contact, coupled unisons and dampers at 48 kHz. Each key has a repeatable strike sequence that varies hammer speed, stiffness and attack time. A [six-band felt transient](hammer.blood) follows the hammer impulse. All Sound Off and All Notes Off reset the sequence.

The courses drive four overlapping bridge zones on a [shared soundboard](soundboard.blood) adapted from blood-sound’s Soundboard2D grand ([MIT](../licenses/blood-sound-LICENSE.txt)). Its 144 plate modes run at 12 kHz. Stereo microphone delays, eight reflected paths and the diffuse tail run at 48 kHz. A centered dry signal preserves the attack. Each string partial has a fixed radiation phase and stereo position. Its side signal cancels when summed to mono. A [sympathetic string bank](sympathetic.blood) adapted from blood-sound adds a stereo return from 88 stretched fundamentals, 136 lower-string overtones and 24 duplex resonances. The keys, sostenuto and continuous sustain pedal control coupling and decay. Below B♮3, a Jazz Grand-inspired extension adds four sum tones and two longitudinal modes with velocity-dependent excitation. The bass hammer excites the lower felt bands more strongly, and an extra fast decay shapes the upper partials of wound strings.

The solo brass bank has 12 slots for overlapping attacks and release tails. The lip valve, bore and [bell](brass_bell.blood) run at 96 kHz with two samples averaged per output frame. Overlapping notes on the same partial move the tube and lips together while retaining bore pressure. Changes of register use a fresh attack. The port omits the original phrase performer and room processing.

[Envelope interpolation](envelopes.blood) reads the [fitted gains](envelope_data.blood) directly. Each of the two tables contains 18 keys × 3 velocities × 16 time points × 64 partial gains in row-major order. Each pair of hex digits represents one original unsigned byte. There are no waveforms or oscillator states in the tables.

| Fit input | SHA-256 of original NPY |
|---|---|
| keys3-envelope.npy | `c1e2d2dacc39c2f1159402e9b41306263fdba8c04f5b6c17ba5f14ba2051245c` |
| keys3-upper_envelope.npy | `f82472d6aa55e632c162d82f304ee8cf87a1ad14a58ae82d5860730efb553469` |

Run `blood test physical` for model output and the overlapping-note comparison. Run `blood test app -k "concert monitor"` to exercise sustain, panic and swapping back to a prepared bank.

[Grand voicing](piano_voicing.blood) adjusts the radiated sound after the string simulation. The table compares isolated Chimera and dry blood-sound Jazz Grand notes at three velocities, from A0 through C7. Each entry scales one of 13 partial groups at attack, body or tail. The render interpolates between touches and stages, holds the nearest calibration beyond the sampled range, and carries the current balance through restrikes. This changes neither the wire frequencies nor the hammer feedback.

Run [`make webclap`](../webclap/README.md) at the repository root to export these five players and the other 15 physical instruments as a collection and as individual WebAssembly plugins.
