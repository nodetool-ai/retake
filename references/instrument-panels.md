# Instrument windows

Choose **+ Track → Synths** to start with a single patch, or **+ Track → Drum machines** for a kit. Select the faceplate or its name. The new track opens its instrument window once the audio is ready. **All** still offers individual sounds, mixed starters and sounds from this song.

For an existing track, click its instrument name marked **↗** under the track name, **Open ↗** in the channel strip, or the instrument name in the mixer. Each track keeps one window. Click the same name to raise it, or open other tracks alongside it. **Sound ›** cycles through the supported sound slots on a track. The preset picker remains available separately.

## Play and edit

- Click a key, a drum pad or **Audition** for a short dry preview of the current draft. The preview leaves the timeline, record arm and MIDI setup alone. The octave buttons change preview pitch. A pitch lever or wheel previews the last key with up to two semitones of bend on release.
- To hear slide or portamento, turn it on and play a second key before the first preview ends. The TB-303's **Slide Time** scale is in milliseconds.
- Drag a knob up or down. Drag a fader in the direction of its slot. Hold **Shift** for smaller steps. Use the arrow keys with a focused control, or double-click to return it to its factory setting. Control edits and unassigned preset selections are heard in realtime during playback through the track's full mixer strip and effects (with a 10 ms click-free crossfade); **Revert** or local **Undo** back to the saved state crossfades smoothly back to the saved take.
- Right-click (or **Ctrl+click** on macOS) any knob, fader, switch or vowel pad and choose **Add automation lane** to open an editable automation lane directly under the track in the studio timeline. Click to insert breakpoints, drag to shape the curve (hold **Shift** for fine adjustment), double-click a breakpoint to remove it, or click **×** / right-click **Remove automation** to clear it. Automated parameters show a cyan indicator dot on the faceplate, move live during playback, and update playing audio in realtime before saving undoably to `song.json`.
- During playback (and when playing an armed MIDI keyboard), active keyboard keys and drum pads light up and depress in realtime (including polyphonic chords and octave folding on compact boards such as the TB-303).
- Switch programs with the arrows or the preset menu. A check mark identifies an assigned sound. A dot marks an edit. On the sampler, select a parameter on the chart or keypad, then drag the large data wheel. In CHOIRX, drag the vowel point to move both axes.
- **Reset** returns the selected patch to its factory values. **Revert** discards the window's drafts. **Apply** saves all edited sounds assigned to this track in one operation and hands off seamlessly when the new take renders. Switching between two assigned sounds keeps both. **Replace** substitutes an unassigned preset for the indicated sound, including its explicit note references.
- **Cmd+Z** or **Ctrl+Z** steps back through local control edits, then uses song undo when no draft remains. **Space** toggles the transport. **Esc** dismisses the program list first and then closes the window. Closing an edited instrument window keeps and saves its changes automatically (continuing live playback seamlessly until the new take finishes); use **Revert** before closing to discard changes.

Drum keys audition hits and the step lights follow the song clock. On the 808, click a printed drum name around **Instrument** to play it, or click the center knob to browse all hits. On the 909, KR-55 and DMX, play a drum to choose which voice a shared level control adjusts. **Power** switches turn preview audio on and off without muting the track.

On new MD-16 and DRUMX tracks, MIDI note 36 plays pad 1 and consecutive notes play the remaining pads in order. Classic drum machines use General MIDI assignments for their main hits.

On the 808, 909 and 606, click a row of the printed scale to set the light speed, following the [TR-808 pre-scale chart](https://cdn.roland.com/assets/media/pdf/TR-808_OM.pdf). On the 303, choose a division under **Time Mode**. These controls leave the song tempo and pattern intact. The DR-110 LCD shows the current 16 steps of the track in sixteenths. Edit patterns in the timeline.

The panels draw on the existing Retake sound engines. Their labels and control ranges follow the available engine parameters. Tempo markings show the song tempo. The MS-20 patch bay switches between the routes modeled in the engine. Physical connectors and hardware storage labels are visual details.

The 30 editors cover 275 built-in patches and hits. A song's own code, external sample collections, audio clips and acoustic models keep their existing controls.

## Photographic references

The front panels are drawn in Blood UI. The photos below guided the proportions, materials, switch groups, colors and lettering. No reference photograph is bundled with the app.

| Retake window | Instrument photo | Details |
|---|---|---|
| TR-808 | [Roland TR-808](https://foundsound.com.au/products/19582) | Black chassis, alternate tom and conga switches, four colors of step keys. |
| TR-909 | [Roland TR-909](https://www.matrixsynth.com/2015/10/vintage-roland-tr-909-drum-machine-sn.html) | Ivory face, individual drum strips, seven-segment tempo display and paired trigger keys. |
| TB-303 | [Roland TB-303](https://foundsound.com.au/products/23124) | Silver case, six tone controls, wide selector grips and one octave of pitch keys. |
| JUNO-X 60 | [Roland JUNO-60](https://fr.audiofanzine.com/synthe-analogique/roland/juno-60/) | Red and blue section bars, fluted sliders, chorus switches and wooden cheeks. |
| MOOGX D | [Minimoog Model D](https://studiosounds.ch/keyboards/3470-moog-minimoog-model-d.html) | Walnut cabinet, oscillator bank, color-coded rocker switches and paired wheels. |
| PROPHET-X 5 | [Sequential Circuits Prophet-5](https://vintagetechnologyarchive.com/synth/sequential-circuits/prophet-5/) | Poly-Mod section, paired oscillator strips, program memory and wooden rails. |
| DXXX | [Yamaha DX7](https://artsandculture.google.com/asset/yamaha-dx7-dexed/LwEVDy5Vw-TSVg) | Membrane keys, numbered programs and the selected FM algorithm diagram. |
| TR-606 | [Roland TR-606](https://foundsound.com.au/products/25905) | Silver shell, compact accent and voice knobs and sixteen switches. |
| SH-101 | [Roland SH-101](https://www.matrixsynth.com/2017/06/roland-sh-101-keyboard-synthesizer-sn_9.html) | Gray slider panel, colored fader caps and short keyboard. |
| Jupiter-8 | [Roland Jupiter-8](https://www.presetpatch.com/synth/roland-jupiter-8) | Horizontal section bands, colored patch keys and a red numeric display. |
| LinnDrum | [LinnDrum LM-2](https://www.matrixsynth.com/2013/03/linn-drum-lm-2-vintage-drum-machine.html) | Wooden side panels, fader rows, numeric displays and drum keys. |
| DMX | [Oberheim DMX](https://www.matrixsynth.com/2015/08/vintage-1980s-oberheim-dmx-digital-drum.html) | Blue striping, vertical mixer channels and rows of performance buttons. |
| MS-20 | [Korg MS-20](https://www.vintagesynth.com/korg/ms-20) | High-pass and low-pass filters, signal path markings and a patch bay. |
| Odyssey | [ARP Odyssey](https://www.vintagesynth.com/arp/odyssey-1) | Slider-led synthesis sections and color-coded caps. |
| OB-Xa | [Oberheim OB-Xa](https://www.matrixsynth.com/2019/04/oberheim-ob-xa-8-voice-fully-serviced.html) | Blue rules, paired oscillator controls and program buttons. |
| CR-78 | [Roland CR-78](https://soundgas.com/products/roland-cr-78-compurhythm-220v) | Wooden cabinet, rhythm switches and colored accent keys. |
| DR-110 | [Boss DR-110](https://en.audiofanzine.com/drum-machine/boss/dr-110/) | Compact enclosure, pattern LCD and rubber trigger pads. |
| KR-55 | [Korg KR-55](https://soundgas.com/products/korg-kr-55-rhythm-55-separate-outputs) | Two ranks of rhythm controls and contrasting colored selector switches. |
| SDS-V | [Simmons SDS-V](https://www.matrixsynth.com/2014/12/simmons-sds-v-sds-5-analog-drum.html) | Five voice cards, four trigger strengths per card and a channel mixer. |
| Drumtraks | [Sequential Circuits Drumtraks](https://soundgas.com/products/sequential-circuits-inc-drumtraks) | Membrane keys, numeric indicators and a dedicated voice selection bank. |
| Solina | [ARP Solina String Ensemble](https://fr.audiofanzine.com/synthe-analogique/arp/solina-string-ensemble/) | Low profile, horizontal sliders and contrasting orchestral register keys. |
| HammondX B-3 | [Hammond B-3](https://bplsv.com/manfacturers/backline/keyboards/hammond/b3.shtml) | Two manuals, drawbars, reversed preset keys and tonewheel controls. |
| Sampler | [Akai S950](https://www.smemmusic.ch/en/akai-s950-midi-analog-digital-sampler) | Rack ears, LCD, parameter chart, keypad and a data wheel for the selected control. |

## Retake designs

The [wavetable interface reference](https://www.productionmusiclive.com/blogs/news/117968965-top-10-vst-au-plugin-synths-2016) informed WT-1's oscillator and filter displays. The [Akai MPC2000XL](https://foundsound.com.au/products/28457) informed the pad grid, LCD and soft keys in Modern drums. The other fronts use layouts specific to the corresponding Retake engines.

| Window | Details |
|---|---|
| FableSynth WT-1 | Two oscillators, wavetable displays, a filter graph and envelopes. |
| BL-303 | A compact bass panel with oscillator, filter and envelope controls. |
| DRUMX | Voice editing, tone and transient shaping, and a playable drum bank. |
| Modern drums | A controller layout with a 4 × 4 pad grid, LCD and voice-dependent encoders. |
| 808 Bass | An 808-style bass voice with a keyboard and a decay display. |
| CHOIRX | A two-axis vowel control and ensemble, vibrato and envelope controls. |
| STRATA | A source display with grain position, density and envelope controls. |

## Check the panels

With a current local app build, these commands render the actual editor views to PNGs and test two editor windows offscreen. Both use headless surfaces and run without an open song or an audio device.

```sh
mkdir -p build/instruments
build/retake-app --instrument-shots build/instruments
build/retake-app --probe-instruments
```

Append a sound ID such as `rt_808_bd` to the screenshot command for one panel. The [factory programs](../instruments/programs.blood) supply both playback and the editor's initial values. [Control mappings](../instruments/mappings.blood) define the saved parameter names and ranges. See the [song format](song-format.md) for lane settings.
