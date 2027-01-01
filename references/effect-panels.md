# Effect windows

This file is the design target for all effect windows. It covers 41 windows: 9 older plugins and 32 individual processors. It is a design and not a description of the present app.

[ui-style.md](ui-style.md) sets the colors, type and surfaces. [studio-fx.md](studio-fx.md) gives the range and default of each stored key. This file decides where each control goes.

## Principles

1. **One picture, then the dials.** The picture shows what the effect does to the sound. The dials give exact values.
2. **The picture is a control.** Its handles set the main values. A handle and its dial always move together.
3. **Three main controls and Mix.** All other controls are behind **More**.
4. **The control matches the value.** A choice is a row of keys. A switch is a latch. Only a continuous value is a dial.
5. **One design for all effects.** Do not draw hardware faceplates. Instruments have faceplates; effects do not.
6. **Show only true signals.** Label a calculated curve as a model. Do not animate data that the audio engine does not publish.

## The window

```text
┌────────────────────────────────────────────┐
│               Keys · Hall                  │  caption, 30 pt
│ ⏻  HALL                  IN ▂▃▅  OUT ▂▄▆  │  title, 24 pt
│ ┌────────────────────────────────────────┐ │
│ │  ┊█▆▅▄▃▂▂▁▁                            │ │  picture, 128 pt
│ │  ○                        ○            │ │
│ └────────────────────────────────────────┘ │
│  0        1        2        3        4 s   │  axis, 14 pt
│  [ key ][ key ][ key ]          [ Freeze ] │  keys, 28 pt
│     DECAY     SIZE      DAMP       MIX     │  main row, 76 pt
│ More ›   Predelay 40 ms · Low cut 120 Hz   │  More, 24 pt
└────────────────────────────────────────────┘
```

- The width is 460 pt. The closed height is about 370 pt. All effects with a picture use this height.
- The key row stays empty if the effect has no keys. Thus the dials stay at the same place in each window.
- Mix is the last dial at the right. Its default and key do not change. The repair effects and some older plugins are exceptions; their sections give the order.
- Each open row in More adds 80 pt and holds up to four controls. The window grows down.
- If the screen is too short, More scrolls. The picture and main row stay in view.

### Title

- The power key is at the left. A bypassed window keeps its values readable and uses muted ink.
- Small input and output meters are at the right, with the same scale. They show the peak in dB on hover.
- For an effect that reduces gain, show `GR −3.2 dB` before the meters.

### More

- The closed row lists the hidden values that differ from their defaults. It shows a maximum of three, then `+2`.
- With no changed values, the row shows only **More**.
- More opens by itself if a hidden control is held or has a suggestion. The row then has the same dot or ring as the control.
- Remember the open state for each window until it closes. Do not write it to the song.

## Controls

| Control | Use | Behavior |
|---|---|---|
| Dial | Continuous value | Keep the present dial: drag, Shift for fine, arrow keys, double-click for default, click the value to type. |
| Keys | 2–5 choices | One raised key in a groove. Left and right arrows change the choice. |
| Menu | 6 or more choices | One field that opens a list. Do not step through choices with a click. |
| Latch | On or off | A key with a word. Use a filled shape for on, not only a color. |
| Multi-latch | A bit mask | One latch for each bit. Show a name for each bit, never the mask number. |
| Lane menu | Sidechain source | Show the color bar, number and name of each track. The first entry is **Self**. |
| Handle | One or two values in the picture | A 12 pt dot with a 24 pt target. Show the values beside it during a drag. |
| Stepper | A whole number with a small range | `−`, value, `+`. |

All controls keep the same support for held values, suggestions, MIDI learn and undo. Each handle has a keyboard equivalent, because its dial or its key does the same job. One drag is one undo step.

### Values

These rules change only the text. The stored values stay the same.

- Show an amount from 0 to 1 as a percentage. Show width as a percentage, where 100% is the original width.
- Put the unit in the value, not in the label: `+7 st`, `45°`, `4.0 m`, `0.50 Hz`, `−16 LUFS`.
- Show pan angles with a direction: `45° right`, `front`, `180° back`.
- Write choices as words: `Saw down`, `Sample & hold`, `Dotted 1/8`, `Minor 7`.
- Use one name for one job: **Decay**, **Predelay**, **Low cut**, **High cut**, **Damp**, **Width**, **Rate**, **Output**. `HP` and `LP` become Low cut and High cut.

### Color

- Text color: the model curve and the handles.
- Cyan: live signal only.
- Orange: held or suggested values only. An orange handle also has a solid center or a hollow ring.
- Red: not used in an effect window. A meter that clips also shows the word **Clip**.

## Pictures

Each effect uses one of eight pictures. Build each picture one time and give it different inputs.

| Picture | Horizontal axis | Vertical axis | Live signal |
|---|---|---|---|
| **Tail** | Time | Level | Output level at the left edge |
| **Gate** | Time | Level | Input peaks of the last 3 s |
| **Taps** | Time, with beat lines | Level | Output level |
| **Cycle** | One modulation cycle | Depth | The present phase, if published |
| **Field** | Left and right | Front and back | Source position, if published |
| **Spectrum** | 20 Hz–20 kHz, logarithmic | dB | Input and output spectrum |
| **Curve** | Input level or time | Output level | Present input level |
| **History** | The last 3 s | dB | Gain change |

## Older plugins

| Window | Picture | Main row | Keys | More | Change from now |
|---|---|---|---|---|---|
| **EQ** | Spectrum | Frequency, Gain, Q of the selected band | Band 1–4; Low shelf, Bell, High shelf | — | Keep the layout. Scroll on a handle sets Q. EQ has no Mix. |
| **OTT** | Curve, plus three band meters | Depth, Time, Up, Down | — | — | Put the band meters beside the curve, with a center line for up and down. |
| **COMP** | Curve at the left, History at the right | Threshold, Ratio, Attack, Release | — | Sidechain (lane menu), Key low cut | Drag the knee of the curve for threshold and ratio. |
| **FINISH** | Spectrum, with the mono range shaded | Width, Tilt, Push, Trim | Clip | Low cut, Mono | Add the picture. Drag the low cut and the mono edge. Show clip reduction in the title. |
| **SAT** | Curve | Drive, Tone, Mix, Output | Tape, Tube, Clip | High cut | Draw the live input level on the curve. |
| **AMP** | Spectrum of cabinet and tone | Gain, Bass, Mid, Treble | SVT, B-15, Modern, Tweed | Cab (keys), DI mix, Output | Replace the two arrow pickers with keys. Show the cab name in the picture. |
| **LIMITER** | History | Ceiling | — | — | Use the reduction history as the picture. Draw the ceiling as a line to drag. |
| **REVERB** | Tail | Plate, Decay, Damp | — | — | Add the picture. Show the send and return levels in the title. |
| **FX** | None | FX A, FX B, Mix | Program grid | — | Keep the present window for old songs. The add menu does not offer it. |

SAT, AMP, OTT and EQ do not follow the rule for Mix, because people know the present order.

## Reverb

The **Tail** picture starts with the source as a thin line. The predelay gap follows, then the decay. The curve is a model from the settings.

- Drag the first handle left or right for Predelay.
- Drag the second handle left or right for Decay. It stands where the level is −60 dB.
- If the effect has different decays for low and high sound, draw one line for each and name them **Low**, **Mid** and **High** at the end.
- The time axis grows in steps: 1, 2, 4, 8, 16, 32 s. It does not change during a drag.

### Room

- **Main:** Decay `t60_s`, Size `size`, Damp `damp`.
- **More:** Predelay `predelay_ms`, Low cut `hp_hz`, Width `width`.

### Hall

- **Main:** Decay `t60_s`, Size `size`, Damp `damp`.
- **More:** Predelay `predelay_ms`, Low cut `hp_hz`, Width `width`, Motion `mod_depth`.

### Tile Chamber

- **Picture:** three decay lines. A dotted line shows the shell if Shell level is above 0.
- **Main:** Decay `t60_mid_s`, Size `size`, Warmth `warmth`.
- **More, decay:** Low decay `t60_low_s`, High decay `t60_high_s`, Predelay `predelay_ms`.
- **More, speaker:** Low cut `spk_hp_hz`, High cut `spk_lp_hz`.
- **More, shell:** Shell level `shell_gain`, Shell decay `shell_t60_s`, Shell coupling `shell_couple`.
- **More, output:** Width `width`, Coherence `coherence`, Output `gain_db`, Variation `seed`.

### Steel Plate

- **Picture:** two decay lines. Damp is the frequency between them.
- **Main:** Low decay `t60_low_s`, High decay `t60_high_s`, Damp `damp_hz`.
- **More, plate:** Size `size`, Dispersion `dispersion`, Motion `mod_depth`, Motion rate `mod_rate_hz`.
- **More, tone:** Predelay `predelay_ms`, Low cut `hp_hz`, High cut `lp_hz`, Side low cut `side_hp_hz`.
- **More, output:** Width `width`, Coherence `coherence`, Output `gain_db`, Variation `seed`.

**Variation** is not a dial. It is a **New** key beside the present number. The number accepts typed input. A new seed rebuilds the processor and clears its tail, so a slow drag has no use here.

### Spring

- **Picture:** the tail with one line of echoes for each spring.
- **Keys:** 1, 2, 3 springs `springs`.
- **Main:** Decay `t60_s`, Drip `drip`, Damp `damp`.
- **More, spring:** Chirp `chirp_hz`, Coupling `coupling`, Motion `mod_depth`, Predelay `predelay_ms`.
- **More, output:** Low cut `hp_hz`, High cut `lp_hz`, Side low cut `side_hp_hz`, Width `width`, Output `gain_db`.

### Shimmer

- **Picture:** the tail, with one ghost line above it for each pitch shift. The label of a line is its interval. Drag a line up or down for the interval.
- **Keys:** Freeze `freeze`, In loop `shimmer_in_loop`.
- **Main:** Decay `decay_s`, Shimmer `shimmer_mix`, Shift `shift_st`.
- **More, second voice:** Shift 2 `shift2_st`, Shift 2 level `shift2_mix`.
- **More, space:** Predelay `pre_delay_ms`, Size `size`, Diffusion `diffusion`, Width `width`.
- **More, tone:** Damp `damp_hz`, Low cut `low_cut_hz`, Motion `mod_depth`, Motion rate `mod_hz`.

While Freeze is on, draw the tail as a flat line and write **Frozen** in the picture. Dim the Decay dial.

### Gated Verb

- **Picture:** Gate. The threshold is a horizontal line over the live input. The gate shape stands beside it.
- **Handles:** threshold line, end of hold, end of release.
- **Keys:** Flat, Reverse, Snappy `shape`.
- **Main:** Threshold `thresh_db`, Hold `hold_ms`, Release `gate_release_ms`.
- **More:** Density `density`, Predelay `pre_delay_ms`, Damp `damp_hz`, Low cut `low_cut_hz`, Width `width`.

### Reverse Bloom

Use the Gated Verb window. It is the same processor with a different start value.

- **Keys:** Flat, Reverse, Snappy `shape`. Reverse is the default here.
- **Main:** Threshold `thresh_db`, Hold `hold_ms`, Release `gate_release_ms`.
- **More:** Density `density`, Predelay `pre_delay_ms`, Damp `damp_hz`, Low cut `low_cut_hz`, Width `width`.

## Measured rooms

These effects are recordings of real places. Show the place first.

- **Picture:** the measured tail from the impulse response, not a model. Put the place and its decay in the corner.
- **Handles:** the start for Predelay, and a fade line for Decay. Draw the removed part of the tail as an outline.
- Decay can only make the tail shorter. Show it as **Length**, from 25% to 100%.
- A change of Length rebuilds the processor and clears the tail. Move the picture during the drag, and send the value on release.
- A stored 0 in Low cut or High cut means **Off**.

| Window | Place | Decay (T30) |
|---|---|---|
| Maida Vale | BBC Maida Vale Studio MV5, live room | about 0.5 s |
| St Margaret’s | St Margaret’s Church, York | about 1.4 s |
| Guildhall | York Guildhall, Council Chamber | about 0.9 s |
| Heslington | Heslington Church, York | about 1.6 s |

### Maida Vale

- **Main:** Length `decay_scale`, Predelay `predelay_ms`, Width `width`.
- **More:** Low cut `low_cut_hz`, High cut `high_cut_hz`, Output `gain_db`.

### St Margaret’s

- **Main:** Length `decay_scale`, Predelay `predelay_ms`, Width `width`.
- **More:** Low cut `low_cut_hz`, High cut `high_cut_hz`, Output `gain_db`.

### Guildhall

- **Main:** Length `decay_scale`, Predelay `predelay_ms`, Width `width`.
- **More:** Low cut `low_cut_hz`, High cut `high_cut_hz`, Output `gain_db`.

### Heslington

- **Main:** Length `decay_scale`, Predelay `predelay_ms`, Width `width`.
- **More:** Low cut `low_cut_hz`, High cut `high_cut_hz`, Output `gain_db`.

## Spatial

The **Field** picture is a view from above. The head is in the center and its nose points up. Rings show the distance. Left and right match the speakers.

- The distance scale is logarithmic, so 1 m and 30 m are both easy to set.
- Drag the source around the head for Azimuth, and toward or away from it for Distance.
- Hold Shift to change only the angle. A double-click puts the source at its default position.

### Binaural

- **Picture:** Field, with a small side view at the right for Elevation. Drag the dot in the side view up or down.
- **Main:** Azimuth `azimuth_deg`, Elevation `elevation_deg`, Distance `distance_m`.
- **More:** Room `room_mix`, Ear shape `pinna`, Head size `head_radius_cm`.
- **Note under the picture:** “Use headphones.” Show it only in this window.

### Orbit

- **Picture:** Field with the full path of the source. An arrow shows the direction. Drag the path for Azimuth and Distance. Drag its end for Span.
- **Keys:** Manual, Orbit, Flyby, Pendulum `motion`.
- **Main:** Rate `motion_hz`, Distance `distance_m`, Doppler `doppler`.
- **More:** Span `span_m`, Azimuth `azimuth_deg`, Distance fade `dist_atten`.

In Manual, the path is a point. Dim Rate and Span, because they have no effect there. In the other modes, Azimuth turns the path. In Orbit, Span and Distance are the two half-widths of an ellipse. In Flyby and Pendulum, the path is a line: Span is its half-length, and Distance is its offset from the head.

### Flyby

Use the Orbit window. It is the same processor with Flyby as the default motion.

- **Keys:** Manual, Orbit, Flyby, Pendulum `motion`.
- **Main:** Rate `motion_hz`, Distance `distance_m`, Doppler `doppler`.
- **More:** Span `span_m`, Azimuth `azimuth_deg`, Distance fade `dist_atten`.

## Delay and modulation

### Tape Echo

- **Picture:** Taps. Each active head has its own row of repeats. Lines show the beats of the song tempo.
- **Handles:** drag the first repeat left or right for Time. Drag the last repeat up or down for Feedback.
- Time snaps to a note value within 6 pt. Shift turns the snap off. The label shows both: `375 ms · dotted 1/8`.
- **Keys:** heads 1, 2, 3 as a multi-latch `head_mask`; Classic, Even, Dotted `spacing`. The last active head cannot go off.
- **Main:** Time `time_ms`, Feedback `feedback`, Wow & flutter `wow_flutter`.
- **More:** Wear `wear`, Spring `reverb_mix`, Bass `bass_db`, Treble `treble_db`, Spread `stereo_spread`.

The song stores milliseconds, so the time does not follow a later tempo change. Above 100% Feedback, the echo can build by itself. Mark that part of the dial, and write **Self-oscillates** in the picture.

### Grains

- **Picture:** Taps. Short bars show the length, density and scatter of the grains. Their height shows pitch. A reversed grain has its point at the left.
- The bars are a model with a fixed pattern. Do not present them as the real grains.
- **Handles:** the center of the cloud for Delay, its edge for Scatter.
- **Keys:** Freeze `freeze`.
- **Main:** Grain `grain_ms`, Density `density_hz`, Pitch `pitch_st`.
- **More, cloud:** Delay `delay_ms`, Scatter `pos_jitter_ms`, Pitch scatter `pitch_jitter_st`, Reverse `reverse_prob`.
- **More, output:** Feedback `feedback`, Damp `damp_hz`, Spread `stereo_spread`.

### Spectral Blur

- **Picture:** Spectrum. The input is a thin line and the blurred output is a filled shape. Gate is a horizontal line.
- **Handles:** the gate line, and the slope at the right edge for Tilt.
- **Keys:** Freeze `freeze`.
- **Main:** Blur `blur`, Decay `decay_s`, Phase `phase_scatter`.
- **More:** Tilt `tilt_db`, Gate `gate_db`.

### Chorus

- **Picture:** Cycle, with one line for the left and one for the right.
- **Keys:** I, II, III, IV as a multi-latch `mode_mask`. More than one can be on. With all keys off, write **No chorus mode**.
- **Main:** Depth `depth`, Width `width`.
- **More:** none. Do not show the More row.

### Phaser

- **Picture:** Spectrum with the notches. A shaded band shows the sweep range. This tells more than an LFO shape.
- **Handles:** drag the center notch for Center. Drag the edge of the band for Spread.
- **Keys:** 4, 6, 8, 10, 12 stages `stages`.
- **Main:** Rate `rate_hz`, Depth `depth`, Feedback `feedback`.
- **More:** Center `center_hz`, Spread `spread_oct`, Stereo phase `stereo_phase_deg`.

Feedback has a center at 0. Its arc grows left for negative values and right for positive values.

### Auto Pan

- **Picture:** Cycle. The vertical axis goes from left to right.
- **Handles:** the peak for Depth, and the start of the cycle for Phase.
- **Keys:** use a menu with small wave symbols `shape`: Sine, Triangle, Saw down, Saw up, Square, Sample & hold.
- **Main:** Rate `rate_hz`, Depth `depth`, Width `width`.
- **More:** Phase `phase_deg`.

## Pitch and color

### Pitch

- **Picture:** a vertical pitch scale of ±24 semitones with octave lines. One line shows the source and one shows the result. Stereo detune shows two result lines.
- **Handles:** drag the result up or down in semitones. Shift changes cents.
- **Keys:** Dual, Quad, Stereo detune `mode`.
- **Main:** Semitones `semitones`, Cents `cents`, Detune `detune_cents`. Dim Detune outside Stereo detune.
- **More:** Window `window_ms`, Feedback `feedback`, Damp `damp_hz`.

### Bitcrusher

- **Picture:** Curve. One sine cycle goes in and the stepped result comes out. Bits set the height of the steps, and Downsample sets their width.
- **Handles:** drag up or down for Bits, and left or right for Downsample.
- **Main:** Bits `bits`, Downsample `downsample`, Output `output_db`.
- **More:** Anti-alias `anti_alias`, Jitter `jitter`, Dither `dither`, DC block `dc_block` as a latch.

Show Downsample with the resulting rate: `÷4 · 12 kHz`.

### Formant

- **Picture:** Spectrum with the formant peaks. Above it, one line of vowels: A, E, I, O, U. This is the order of the stored value, 0 to 4.
- **Handles:** drag along the vowel line for Vowel. Drag a peak left or right for Shift.
- **Main:** Vowel `vowel`, Shift `shift_st`, Resonance `resonance`.
- **More, motion:** LFO amount `lfo_amount`, LFO rate `lfo_hz` or LFO division `div`, LFO shape `lfo_shape` (menu), Stereo phase `stereo_phase_deg`.
- **More, sync:** Sync `tempo_sync` (latch), Tempo `bpm`. A value of 0 shows **Song**.
- **More, envelope:** Amount `env_amount`, Attack `attack_ms`, Release `release_ms`, Drive `drive`.
- **More, key:** Internal, External `key`; Source `source_lane` (lane menu). Show Source only with External.

With Sync on, show the division in place of the LFO rate. With Sync off, hide the division and the tempo. This window has the most controls, so this rule matters most here.

### Resonator

- **Picture:** Spectrum. One vertical line shows each resonance. The height shows its level, and the thickness shows its decay.
- **Handles:** drag the lowest line for Root. Its label shows the nearest note: `146.8 Hz · D3`.
- **Keys:** Comb, Modal `kind`; Chord `chord` is a menu.
- **Main:** Root `root_hz`, Decay `decay_s`, Brightness `brightness`.
- **More:** Damp `damp_hz`, Spread `spread`, Output `output_db`.

### Vocoder

- **Picture:** Spectrum as 8–24 bars. Each bar is one band. Cyan shows its live level, if published.
- **Keys:** Carrier `carrier` is a menu: Saw, Pulse, Fifth, Minor 7, Major 7, Noise, Sidechain. Source `source_lane` is a lane menu beside it.
- **Main:** Pitch `carrier_hz`, Formant `formant_shift_st`, Bands `bands` (stepper).
- **More:** Band Q `bandwidth_q`, Unvoiced `unvoiced_mix`, Attack `attack_ms`, Release `release_ms`, Spread `stereo_spread`.

Show Source only if the carrier is Sidechain. Then hide Pitch, because the lane sets the pitch. If Source is Self, write **Choose a carrier track** in the picture. Show Pitch as frequency and note.

### Talkbox

- **Picture:** Spectrum with the smooth mouth curve over the live signal, if published.
- **Keys:** Carrier `carrier`: Saw, Pulse, Chord, Noise, Sidechain. Source `source_lane` follows the Vocoder rule.
- **Main:** Pitch `carrier_hz`, Resonance `resonance`, Brightness `brightness`.
- **More:** Envelope follow `env_follow`, Unvoiced `unvoiced_mix`, Order `order` (stepper).

## Repair

People use these effects to remove a fault. The window must answer two questions: what goes away, and is it only the fault?

- **Picture:** the input as a line, and the removed part as a filled cyan shape.
- **Listen to removed** is a wide latch in the key row. While it is on, the title shows **Listening to removed**. The output of the track is then not the normal sound.
- Mix goes into More for De-hum, De-harsh, De-plosive, De-wind and Leveler. These effects normally stay at 100%. The fourth main position is free for a more important control.
- De-hum and Leveler have no delta key in the engine. Do not show the latch there.

### De-hum

- **Picture:** Spectrum from 20 Hz to 1 kHz, with one notch for each harmonic.
- **Handles:** drag the first notch for Base. Drag the edge of the low shade for Wind.
- **Keys:** 50 Hz and 60 Hz set `base_hz`; Odd only `odd_only`.
- **Main:** Base `base_hz`, Harmonics `harmonics` (stepper), Q `q`, Wind amount `wind_amount`.
- **More:** Wind frequency `wind_hz`, DC block `dc_block` (latch).

### De-harsh

- **Picture:** Spectrum. The active range is light and the rest is dim. The gain cuts hang from the top.
- **Handles:** the low and high edges of the range.
- **Keys:** Listen to removed `delta`.
- **Main:** Depth `depth`, Sharpness `sharpness`, Selectivity `selectivity`.
- **More:** From `lo_hz`, To `hi_hz`, Attack `attack_ms`, Release `release_ms`.

The low edge cannot pass the high edge.

### De-plosive

- **Picture:** History. Each caught plosive is a cyan block with its depth.
- **Keys:** Listen to removed `delta`.
- **Main:** Sensitivity `sensitivity`, Max cut `max_reduction_db`, Cutoff `cutoff_hz`.
- **More:** Release `release_ms`.

### De-wind

- **Picture:** Spectrum from 20 Hz to 1 kHz. The moving cutoff is a cyan line between Min and Max, if published.
- **Handles:** the Min and Max edges.
- **Keys:** Listen to removed `delta`.
- **Main:** Sensitivity `sensitivity`, Reduction `reduction_db`, Max `max_hz`.
- **More:** Min `min_hz`, Attack `attack_ms`, Release `release_ms`.

### Leveler

- **Picture:** History. The center is 0 dB. Boost goes up and cut goes down.
- **Handles:** the top and bottom limits for Max boost and Max cut.
- **Main:** Target `target_lufs`, Speed `speed`, Max boost `max_boost_db`, Max cut `max_cut_db`.
- **More:** Gate `gate_db`, Ceiling `ceiling_db`.

While the input is below the gate, write **Gated** in the picture. Then the person knows why the gain does not move.

## Data from the audio engine

Retake publishes signal data for EQ, COMP, FINISH, SAT, AMP, OTT and the master effects. The 32 processors publish nothing now. Add the data in this order.

| Step | Data | Gives |
|---|---|---|
| 1 | Input and output peak for each open processor | Title meters, input in the Gate picture |
| 2 | Input and output samples for the open window | Spectrum pictures |
| 3 | One gain value | History for De-plosive and Leveler |
| 4 | Modulation phase or source position | The moving dot in Cycle and Field |
| 5 | Band levels, cutoff | Live bars in Vocoder, live line in De-wind |

- Publish only for an open window, as the present monitor does.
- Take model curves from the sound library where it has a response function. Do not copy its DSP math into the app.
- Steps 3–5 need values that the sound library may not expose. Until then, show the model with no moving part.
- With **Reduce motion** on, show positions with no trails and no smooth motion.

## Code structure

- Put the layout in one table: processor, picture, keys, main controls, More groups. `app/rack.blood` reads it in place of the catalog order.
- Change the titles and the value format in the processor catalog. Keep all stored keys, ranges and defaults.
- Keep each picture in its own function. It receives values and meters, and returns shapes and handles.
- Keep one path for edits. A handle sends the same message as its dial.

## Build order

1. Build the layout table, control types, value text and More for all 32 processors. This step helps each window, also without a picture.
2. Publish the input and output peaks. Add the title meters.
3. Build **Hall**, **Tape Echo** and **Orbit**. They prove Tail, Taps and Field.
4. Look at the screenshots in both themes. Correct the design before more work.
5. Build the other reverbs, the measured rooms, the gates and Binaural.
6. Add the spectrum tap. Build the repair, formant, resonator, vocoder, talkbox, blur and phaser windows.
7. Build Cycle and Curve for Chorus, Auto Pan, Pitch and Bitcrusher.
8. Change the older plugins last. They already have working windows.

## Checks

Run all UI checks offscreen with a headless surface and `ui.FakeShell`.

- Each stored control of a processor is in its window exactly one time as a dial, key, menu or stepper. Conditional controls appear in their condition.
- Each control and handle is inside the window, closed and open, at the smallest size.
- A handle and its dial give the same stored value.
- A drag makes one undo step.
- A hidden control with a hold or suggestion opens More.
- The head mask never becomes 0, and the range edges of De-harsh and De-wind never cross.
- Old songs give the same stored values and the same audio after the change.
- Screenshots of all 41 windows are readable in the dark and light themes: bypassed, active, held and suggested.
