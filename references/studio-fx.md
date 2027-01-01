# Studio effects

Click **+** in a free mixer slot on a lane, bus or master. Choose an effect by name. Click its strip label to open its editor. Drag a dial or click its value to type. Double-click a dial to restore the default.

Each strip holds up to eight inserts. You can use each of the 32 effects below once per strip. Drag to reorder, or Option-drag to copy to another strip. Each effect keeps its own settings, power switch and wet/dry mix.

## Editing an effect

Drag a point in the picture or use its matching control. Each drag is one undo step. **More** opens the secondary controls and summarizes changed values when closed. A new hold or suggestion on a hidden control opens that section automatically. The editor keeps this choice until the window closes.

- Drag Tape Echo time near a beat division to snap. Hold Shift to set milliseconds freely.
- Hold Shift while dragging Pitch to adjust cents. In Binaural, Orbit and Flyby, Shift keeps the distance fixed. Double-click the source to reset its position.
- A measured room previews Length while you drag. Releasing it updates the processor and clears the old tail.
- Choose a sidechain in the source list. **Self** uses the current strip. The repair processors with **Listen to removed** send the removed sound to the output while the switch is on.

Cyan shows measured signal. The word **Model** identifies a drawing calculated from the settings. Live data depends on the processor. Leveler shows boosts and cuts. Auto Pan and Spatial Chorus report modulation, moving sources show position, Vocoder shows individual bands and DeWind shows its active cutoff.

## Starting points

- **Keys** — Put Room before Shimmer. Start with Room at 0.6 s and 15% Mix, then Shimmer at +12 semitones, 4 s decay and 18% Mix.
- **Headphones** — Set Binaural to 45° azimuth, 0° elevation and 100% Mix. Orbit and Flyby add motion and Doppler pitch shifts.
- **Drums** — Set Reverse Bloom to 250 ms hold and 60 ms release. Its reverb rises under the hit while the source plays forward.
- **Vocoder and Talkbox** — Select Sidechain as the carrier, then choose a source lane. Formant uses the source lane when Key is External. Self uses the insert input.

## Saving and playback

The chain stores each processor key in signal order. The parameter keys use that prefix. For instance, a Hall insert uses `hall_on`, `hall_t60_s` and `hall_mix`. Older songs with an `fx` slot retain their original program selector and macro values.

Live playback and export use the same 48 kHz processors. The four measured rooms use [recorded impulse responses](../licenses/blood-sound-THIRD-PARTY-NOTICES.md). Changing measured decay or a plate or chamber seed rebuilds the processor and clears its history. Bypass cuts tails. Studio export reserves time for reverb tails and trims trailing silence, with a 30-second limit.

## Parameter reference

The tables give stored values. Mix uses 0–100 percent. A range of 0–1 represents a normalized amount. Switches use 0 for off and 1 for on. For choices, the first entry has value 0.

### Room

| Key | Range or choices | Default |
|---|---|---|
| `room_on` | Off, On | Off |
| `room_t60_s` | 0.1 to 20 | 0.8 |
| `room_predelay_ms` | 0 to 100 | 8 |
| `room_damp` | 0 to 1 | 0.5 |
| `room_size` | 0.35 to 1.8 | 0.65 |
| `room_width` | 0 to 1.5 | 0.9 |
| `room_hp_hz` | 10 to 2000 | 90 |
| `room_mix` | 0 to 100 | 35 |

### Hall

| Key | Range or choices | Default |
|---|---|---|
| `hall_on` | Off, On | Off |
| `hall_t60_s` | 0.1 to 20 | 2.4 |
| `hall_predelay_ms` | 0 to 100 | 22 |
| `hall_damp` | 0 to 1 | 0.42 |
| `hall_size` | 0.35 to 1.8 | 1.25 |
| `hall_width` | 0 to 1.5 | 1 |
| `hall_mod_depth` | 0 to 1 | 0.35 |
| `hall_hp_hz` | 10 to 2000 | 75 |
| `hall_mix` | 0 to 100 | 35 |

### Tile Chamber

| Key | Range or choices | Default |
|---|---|---|
| `tile_chamber_on` | Off, On | Off |
| `tile_chamber_predelay_ms` | 0 to 100 | 26 |
| `tile_chamber_t60_low_s` | 0.1 to 12 | 1.95 |
| `tile_chamber_t60_mid_s` | 0.1 to 12 | 1.9 |
| `tile_chamber_t60_high_s` | 0.1 to 12 | 0.92 |
| `tile_chamber_spk_hp_hz` | 80 to 500 | 145 |
| `tile_chamber_spk_lp_hz` | 250 to 20000 | 7400 |
| `tile_chamber_warmth` | 0 to 1 | 0.16 |
| `tile_chamber_size` | 0.55 to 1.5 | 0.96 |
| `tile_chamber_coherence` | 0 to 1 | 0.34 |
| `tile_chamber_width` | 0 to 2 | 0.96 |
| `tile_chamber_gain_db` | -24 to 12 | 0 |
| `tile_chamber_seed` | 1 to 65535 | 1401 |
| `tile_chamber_shell_gain` | 0 to 1 | 0 |
| `tile_chamber_shell_t60_s` | 0.05 to 2 | 0.32 |
| `tile_chamber_shell_couple` | 0 to 1 | 0 |
| `tile_chamber_mix` | 0 to 100 | 35 |

### Steel Plate

| Key | Range or choices | Default |
|---|---|---|
| `steel_plate_on` | Off, On | Off |
| `steel_plate_t60_low_s` | 0.1 to 12 | 1.65 |
| `steel_plate_t60_high_s` | 0.1 to 12 | 1.05 |
| `steel_plate_damp_hz` | 250 to 20000 | 4200 |
| `steel_plate_predelay_ms` | 0 to 200 | 22 |
| `steel_plate_hp_hz` | 40 to 800 | 190 |
| `steel_plate_lp_hz` | 250 to 20000 | 10500 |
| `steel_plate_dispersion` | 0 to 1 | 0.72 |
| `steel_plate_size` | 0.25 to 2 | 1 |
| `steel_plate_mod_depth` | 0 to 1 | 0.22 |
| `steel_plate_mod_rate_hz` | 0.05 to 2 | 0.41 |
| `steel_plate_side_hp_hz` | 40 to 350 | 165 |
| `steel_plate_coherence` | 0 to 0.85 | 0.3 |
| `steel_plate_width` | 0 to 1.5 | 0.96 |
| `steel_plate_gain_db` | -36 to 24 | 0 |
| `steel_plate_seed` | 1 to 65535 | 1301 |
| `steel_plate_mix` | 0 to 100 | 35 |

### Spring

| Key | Range or choices | Default |
|---|---|---|
| `spring_on` | Off, On | Off |
| `spring_t60_s` | 0.1 to 12 | 1.85 |
| `spring_damp` | 0 to 1 | 0.52 |
| `spring_chirp_hz` | 500 to 8000 | 3100 |
| `spring_drip` | 0 to 1 | 0.62 |
| `spring_springs` | 1 to 3 | 3 |
| `spring_coupling` | 0 to 0.45 | 0.18 |
| `spring_predelay_ms` | 0 to 80 | 4 |
| `spring_hp_hz` | 60 to 500 | 135 |
| `spring_lp_hz` | 250 to 20000 | 5200 |
| `spring_mod_depth` | 0 to 1 | 0.14 |
| `spring_side_hp_hz` | 60 to 350 | 165 |
| `spring_width` | 0 to 1.3 | 0.78 |
| `spring_gain_db` | -36 to 24 | 0 |
| `spring_mix` | 0 to 100 | 35 |

### Shimmer

| Key | Range or choices | Default |
|---|---|---|
| `shimmer_on` | Off, On | Off |
| `shimmer_shift_st` | -24 to 24 | 12 |
| `shimmer_shift2_st` | -24 to 24 | 0 |
| `shimmer_shift2_mix` | 0 to 1 | 0 |
| `shimmer_shimmer_mix` | 0 to 1 | 0.45 |
| `shimmer_shimmer_in_loop` | Off, On | On |
| `shimmer_pre_delay_ms` | 0 to 240 | 24 |
| `shimmer_decay_s` | 0.2 to 30 | 4.2 |
| `shimmer_size` | 0.4 to 1.8 | 1 |
| `shimmer_damp_hz` | 400 to 16000 | 6200 |
| `shimmer_low_cut_hz` | 20 to 2000 | 120 |
| `shimmer_mod_depth` | 0 to 1 | 0.45 |
| `shimmer_mod_hz` | 0.02 to 4 | 0.35 |
| `shimmer_diffusion` | 0 to 1 | 0.72 |
| `shimmer_freeze` | Off, On | Off |
| `shimmer_width` | 0 to 1.5 | 1 |
| `shimmer_mix` | 0 to 100 | 35 |

### Gated Verb

| Key | Range or choices | Default |
|---|---|---|
| `gated_verb_on` | Off, On | Off |
| `gated_verb_pre_delay_ms` | 0 to 200 | 12 |
| `gated_verb_density` | 0 to 1 | 0.8 |
| `gated_verb_shape` | Flat, ReverseBloom, Snappy | Snappy |
| `gated_verb_thresh_db` | -60 to 0 | -32 |
| `gated_verb_hold_ms` | 20 to 1000 | 180 |
| `gated_verb_gate_release_ms` | 2 to 400 | 25 |
| `gated_verb_damp_hz` | 250 to 20000 | 7500 |
| `gated_verb_low_cut_hz` | 20 to 2000 | 110 |
| `gated_verb_width` | 0 to 2 | 1 |
| `gated_verb_mix` | 0 to 100 | 35 |

### Reverse Bloom

| Key | Range or choices | Default |
|---|---|---|
| `reverse_bloom_on` | Off, On | Off |
| `reverse_bloom_pre_delay_ms` | 0 to 200 | 12 |
| `reverse_bloom_density` | 0 to 1 | 0.8 |
| `reverse_bloom_shape` | Flat, ReverseBloom, Snappy | ReverseBloom |
| `reverse_bloom_thresh_db` | -60 to 0 | -32 |
| `reverse_bloom_hold_ms` | 20 to 1000 | 180 |
| `reverse_bloom_gate_release_ms` | 2 to 400 | 25 |
| `reverse_bloom_damp_hz` | 250 to 20000 | 7500 |
| `reverse_bloom_low_cut_hz` | 20 to 2000 | 110 |
| `reverse_bloom_width` | 0 to 2 | 1 |
| `reverse_bloom_mix` | 0 to 100 | 35 |

### Maida Vale

| Key | Range or choices | Default |
|---|---|---|
| `maida_vale_on` | Off, On | Off |
| `maida_vale_predelay_ms` | 0 to 200 | 0 |
| `maida_vale_decay_scale` | 0.25 to 1 | 1 |
| `maida_vale_low_cut_hz` | 0 to 1000 | 80 |
| `maida_vale_high_cut_hz` | 0 to 22000 | 14000 |
| `maida_vale_width` | 0 to 2 | 1 |
| `maida_vale_gain_db` | -24 to 12 | 0 |
| `maida_vale_mix` | 0 to 100 | 35 |

### St Margaret’s

| Key | Range or choices | Default |
|---|---|---|
| `st_margarets_on` | Off, On | Off |
| `st_margarets_predelay_ms` | 0 to 200 | 0 |
| `st_margarets_decay_scale` | 0.25 to 1 | 1 |
| `st_margarets_low_cut_hz` | 0 to 1000 | 80 |
| `st_margarets_high_cut_hz` | 0 to 22000 | 14000 |
| `st_margarets_width` | 0 to 2 | 1 |
| `st_margarets_gain_db` | -24 to 12 | 0 |
| `st_margarets_mix` | 0 to 100 | 35 |

### Guildhall

| Key | Range or choices | Default |
|---|---|---|
| `guildhall_on` | Off, On | Off |
| `guildhall_predelay_ms` | 0 to 200 | 0 |
| `guildhall_decay_scale` | 0.25 to 1 | 1 |
| `guildhall_low_cut_hz` | 0 to 1000 | 80 |
| `guildhall_high_cut_hz` | 0 to 22000 | 14000 |
| `guildhall_width` | 0 to 2 | 1 |
| `guildhall_gain_db` | -24 to 12 | 0 |
| `guildhall_mix` | 0 to 100 | 35 |

### Heslington

| Key | Range or choices | Default |
|---|---|---|
| `heslington_on` | Off, On | Off |
| `heslington_predelay_ms` | 0 to 200 | 0 |
| `heslington_decay_scale` | 0.25 to 1 | 1 |
| `heslington_low_cut_hz` | 0 to 1000 | 80 |
| `heslington_high_cut_hz` | 0 to 22000 | 14000 |
| `heslington_width` | 0 to 2 | 1 |
| `heslington_gain_db` | -24 to 12 | 0 |
| `heslington_mix` | 0 to 100 | 35 |

### Binaural

| Key | Range or choices | Default |
|---|---|---|
| `binaural_on` | Off, On | Off |
| `binaural_azimuth_deg` | -180 to 180 | 45 |
| `binaural_elevation_deg` | -45 to 90 | 0 |
| `binaural_distance_m` | 0.5 to 30 | 1.5 |
| `binaural_head_radius_cm` | 7 to 10.5 | 8.75 |
| `binaural_pinna` | 0 to 1 | 0.85 |
| `binaural_room_mix` | 0 to 1 | 0.15 |
| `binaural_mix` | 0 to 100 | 100 |

### Orbit

| Key | Range or choices | Default |
|---|---|---|
| `orbit_on` | Off, On | Off |
| `orbit_azimuth_deg` | -180 to 180 | 0 |
| `orbit_distance_m` | 0.5 to 80 | 4 |
| `orbit_doppler` | 0 to 1 | 1 |
| `orbit_dist_atten` | 0 to 1 | 0.7 |
| `orbit_motion_hz` | 0.01 to 8 | 0.25 |
| `orbit_span_m` | 0.5 to 75 | 20 |
| `orbit_motion` | Manual, Orbit, Flyby, Pendulum | Orbit |
| `orbit_mix` | 0 to 100 | 100 |

### Flyby

| Key | Range or choices | Default |
|---|---|---|
| `flyby_on` | Off, On | Off |
| `flyby_azimuth_deg` | -180 to 180 | 0 |
| `flyby_distance_m` | 0.5 to 80 | 4 |
| `flyby_doppler` | 0 to 1 | 1 |
| `flyby_dist_atten` | 0 to 1 | 0.7 |
| `flyby_motion_hz` | 0.01 to 8 | 0.25 |
| `flyby_span_m` | 0.5 to 75 | 20 |
| `flyby_motion` | Manual, Orbit, Flyby, Pendulum | Flyby |
| `flyby_mix` | 0 to 100 | 100 |

### Tape Echo

| Key | Range or choices | Default |
|---|---|---|
| `tape_echo_on` | Off, On | Off |
| `tape_echo_time_ms` | 40 to 900 | 240 |
| `tape_echo_feedback` | 0 to 1.15 | 0.45 |
| `tape_echo_wow_flutter` | 0 to 1 | 0.25 |
| `tape_echo_wear` | 0 to 1 | 0.2 |
| `tape_echo_bass_db` | -12 to 12 | 0 |
| `tape_echo_treble_db` | -12 to 12 | -1.5 |
| `tape_echo_stereo_spread` | 0 to 1 | 0.6 |
| `tape_echo_reverb_mix` | 0 to 1 | 0.15 |
| `tape_echo_head_mask` | 1 to 7 | 5 |
| `tape_echo_spacing` | Classic, Even, Dotted | Classic |
| `tape_echo_mix` | 0 to 100 | 35 |

### Chorus

| Key | Range or choices | Default |
|---|---|---|
| `chorus_on` | Off, On | Off |
| `chorus_depth` | 0 to 1 | 1 |
| `chorus_width` | 0 to 1.5 | 1 |
| `chorus_mode_mask` | 0 to 15 | 2 |
| `chorus_mix` | 0 to 100 | 35 |

### Grains

| Key | Range or choices | Default |
|---|---|---|
| `grains_on` | Off, On | Off |
| `grains_delay_ms` | 10 to 1200 | 250 |
| `grains_grain_ms` | 15 to 350 | 90 |
| `grains_density_hz` | 2 to 50 | 14 |
| `grains_pitch_st` | -24 to 24 | 0 |
| `grains_pitch_jitter_st` | 0 to 12 | 0 |
| `grains_pos_jitter_ms` | 0 to 400 | 30 |
| `grains_reverse_prob` | 0 to 1 | 0 |
| `grains_feedback` | 0 to 0.92 | 0.35 |
| `grains_damp_hz` | 500 to 18000 | 8000 |
| `grains_stereo_spread` | 0 to 1 | 0.7 |
| `grains_freeze` | Off, On | Off |
| `grains_mix` | 0 to 100 | 35 |

### Spectral Blur

| Key | Range or choices | Default |
|---|---|---|
| `spectral_blur_on` | Off, On | Off |
| `spectral_blur_blur` | 0 to 1 | 0.65 |
| `spectral_blur_decay_s` | 0.05 to 10 | 1.5 |
| `spectral_blur_phase_scatter` | 0 to 1 | 0.5 |
| `spectral_blur_tilt_db` | -12 to 12 | 0 |
| `spectral_blur_gate_db` | -96 to 0 | -80 |
| `spectral_blur_freeze` | Off, On | Off |
| `spectral_blur_mix` | 0 to 100 | 35 |

### Phaser

| Key | Range or choices | Default |
|---|---|---|
| `phaser_on` | Off, On | Off |
| `phaser_stages` | Four, Six, Eight, Ten, Twelve | Four |
| `phaser_rate_hz` | 0 to 12 | 0.5 |
| `phaser_depth` | 0 to 1 | 0.75 |
| `phaser_center_hz` | 80 to 6000 | 850 |
| `phaser_spread_oct` | 0 to 5 | 2.5 |
| `phaser_feedback` | -0.95 to 0.95 | 0.45 |
| `phaser_stereo_phase_deg` | 0 to 180 | 90 |
| `phaser_mix` | 0 to 100 | 35 |

### Auto Pan

| Key | Range or choices | Default |
|---|---|---|
| `auto_pan_on` | Off, On | Off |
| `auto_pan_shape` | Sine, Triangle, SawDown, SawUp, Square, SampleHold | Sine |
| `auto_pan_rate_hz` | 0.02 to 20 | 1.5 |
| `auto_pan_depth` | 0 to 1 | 0.8 |
| `auto_pan_width` | 0 to 1 | 1 |
| `auto_pan_phase_deg` | 0 to 360 | 0 |
| `auto_pan_mix` | 0 to 100 | 100 |

### Pitch

| Key | Range or choices | Default |
|---|---|---|
| `pitch_on` | Off, On | Off |
| `pitch_mode` | Dual, Quad, StereoDetune | StereoDetune |
| `pitch_semitones` | -24 to 24 | 0 |
| `pitch_cents` | -100 to 100 | 0 |
| `pitch_detune_cents` | 0 to 50 | 14 |
| `pitch_window_ms` | 10 to 100 | 40 |
| `pitch_feedback` | 0 to 0.85 | 0 |
| `pitch_damp_hz` | 400 to 20000 | 14000 |
| `pitch_mix` | 0 to 100 | 100 |

### Bitcrusher

| Key | Range or choices | Default |
|---|---|---|
| `bitcrusher_on` | Off, On | Off |
| `bitcrusher_bits` | 1 to 24 | 8 |
| `bitcrusher_downsample` | 1 to 64 | 4 |
| `bitcrusher_anti_alias` | 0 to 1 | 0.8 |
| `bitcrusher_jitter` | 0 to 1 | 0 |
| `bitcrusher_dither` | 0 to 1 | 0 |
| `bitcrusher_output_db` | -24 to 12 | 0 |
| `bitcrusher_dc_block` | Off, On | On |
| `bitcrusher_mix` | 0 to 100 | 35 |

### Formant

| Key | Range or choices | Default |
|---|---|---|
| `formant_on` | Off, On | Off |
| `formant_vowel` | 0 to 4 | 0 |
| `formant_shift_st` | -12 to 12 | 0 |
| `formant_resonance` | 0 to 1 | 0.6 |
| `formant_drive` | 0 to 1 | 0 |
| `formant_env_amount` | -1 to 1 | 0 |
| `formant_attack_ms` | 0.1 to 200 | 8 |
| `formant_release_ms` | 1 to 2000 | 140 |
| `formant_lfo_hz` | 0 to 20 | 0.5 |
| `formant_lfo_amount` | 0 to 1 | 0 |
| `formant_bpm` | 0 to 300 | 0 |
| `formant_stereo_phase_deg` | 0 to 360 | 0 |
| `formant_tempo_sync` | Off, On | Off |
| `formant_div` | Whole, Half, Quarter, Eighth, Sixteenth, ThirtySecond, DottedWhole, DottedHalf, DottedQuarter, DottedEighth, DottedSixteenth, DottedThirtySecond, TripletWhole, TripletHalf, TripletQuarter, TripletEighth, TripletSixteenth, TripletThirtySecond | Half |
| `formant_lfo_shape` | Sine, Triangle, SawDown, SawUp, Square, SampleHold | Sine |
| `formant_key` | Internal, External | Internal |
| `formant_source_lane` | Self or lane 1–32 | Self |
| `formant_mix` | 0 to 100 | 35 |

### Resonator

| Key | Range or choices | Default |
|---|---|---|
| `resonator_on` | Off, On | Off |
| `resonator_kind` | Comb, Modal | Comb |
| `resonator_chord` | Octave, Fifth, Minor9, Sus4, Inharmonic, Wood, Glass, Metallic | Minor9 |
| `resonator_root_hz` | 32 to 2000 | 146.83 |
| `resonator_decay_s` | 0.03 to 6 | 0.8 |
| `resonator_damp_hz` | 300 to 18000 | 5200 |
| `resonator_spread` | 0 to 1 | 0.8 |
| `resonator_brightness` | 0 to 1 | 0.5 |
| `resonator_output_db` | -24 to 12 | 0 |
| `resonator_mix` | 0 to 100 | 35 |

### Vocoder

| Key | Range or choices | Default |
|---|---|---|
| `vocoder_on` | Off, On | Off |
| `vocoder_carrier_hz` | 20 to 2000 | 110 |
| `vocoder_formant_shift_st` | -12 to 12 | 0 |
| `vocoder_unvoiced_mix` | 0 to 1 | 0.35 |
| `vocoder_attack_ms` | 0.2 to 100 | 3 |
| `vocoder_release_ms` | 2 to 500 | 25 |
| `vocoder_bandwidth_q` | 1 to 20 | 6 |
| `vocoder_stereo_spread` | 0 to 1 | 0.35 |
| `vocoder_carrier` | Saw, Pulse, ChordFifth, ChordMin7, ChordMaj7, Noise, Sidechain | Saw |
| `vocoder_bands` | 8 to 24 | 16 |
| `vocoder_source_lane` | Self or lane 1–32 | Self |
| `vocoder_mix` | 0 to 100 | 100 |

### Talkbox

| Key | Range or choices | Default |
|---|---|---|
| `talkbox_on` | Off, On | Off |
| `talkbox_carrier_hz` | 30 to 1000 | 110 |
| `talkbox_resonance` | 0 to 1 | 0.75 |
| `talkbox_brightness` | 0 to 1 | 0.65 |
| `talkbox_unvoiced_mix` | 0 to 1 | 0.25 |
| `talkbox_env_follow` | 0 to 1 | 0.9 |
| `talkbox_carrier` | Saw, Pulse, Chord, Noise, Sidechain | Saw |
| `talkbox_order` | 8 to 16 | 14 |
| `talkbox_source_lane` | Self or lane 1–32 | Self |
| `talkbox_mix` | 0 to 100 | 100 |

### De-hum

| Key | Range or choices | Default |
|---|---|---|
| `de_hum_on` | Off, On | Off |
| `de_hum_base_hz` | 40 to 80 | 60 |
| `de_hum_q` | 8 to 60 | 16 |
| `de_hum_wind_hz` | 20 to 200 | 85 |
| `de_hum_wind_amount` | 0 to 1 | 0 |
| `de_hum_harmonics` | 1 to 8 | 4 |
| `de_hum_odd_only` | Off, On | Off |
| `de_hum_dc_block` | Off, On | On |
| `de_hum_mix` | 0 to 100 | 100 |

### De-harsh

| Key | Range or choices | Default |
|---|---|---|
| `de_harsh_on` | Off, On | Off |
| `de_harsh_depth` | 0 to 1 | 0.6 |
| `de_harsh_sharpness` | 0 to 1 | 0.5 |
| `de_harsh_selectivity` | 0 to 1 | 0.5 |
| `de_harsh_lo_hz` | 200 to 8000 | 1000 |
| `de_harsh_hi_hz` | 1000 to 20000 | 12000 |
| `de_harsh_attack_ms` | 0.2 to 50 | 3 |
| `de_harsh_release_ms` | 5 to 400 | 45 |
| `de_harsh_delta` | Off, On | Off |
| `de_harsh_mix` | 0 to 100 | 100 |

### De-plosive

| Key | Range or choices | Default |
|---|---|---|
| `de_plosive_on` | Off, On | Off |
| `de_plosive_cutoff_hz` | 20 to 300 | 130 |
| `de_plosive_max_reduction_db` | 0 to 24 | 15 |
| `de_plosive_sensitivity` | 0 to 1 | 0.6 |
| `de_plosive_release_ms` | 15 to 400 | 80 |
| `de_plosive_delta` | Off, On | Off |
| `de_plosive_mix` | 0 to 100 | 100 |

### De-wind

| Key | Range or choices | Default |
|---|---|---|
| `de_wind_on` | Off, On | Off |
| `de_wind_sensitivity` | 0 to 1 | 0.65 |
| `de_wind_reduction_db` | 0 to 30 | 20 |
| `de_wind_min_hz` | 20 to 60 | 25 |
| `de_wind_max_hz` | 80 to 320 | 200 |
| `de_wind_attack_ms` | 1 to 100 | 8 |
| `de_wind_release_ms` | 20 to 600 | 120 |
| `de_wind_delta` | Off, On | Off |
| `de_wind_mix` | 0 to 100 | 100 |

### Leveler

| Key | Range or choices | Default |
|---|---|---|
| `leveler_on` | Off, On | Off |
| `leveler_target_lufs` | -30 to -10 | -16 |
| `leveler_max_boost_db` | 0 to 18 | 12 |
| `leveler_max_cut_db` | 0 to 18 | 12 |
| `leveler_gate_db` | -60 to -20 | -42 |
| `leveler_speed` | 0 to 1 | 0.5 |
| `leveler_ceiling_db` | -12 to -0.5 | -1 |
| `leveler_mix` | 0 to 100 | 100 |
