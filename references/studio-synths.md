# Studio Synths

Choose **Add Track → Synths → Studio Synths**. Open the track's instrument window to audition keys, compare presets or edit a patch. **Apply** saves the current sound and settings. Right-click a dial and choose **Add automation lane** to draw a curve.

Try **PD Glass Keys** with the two DCW controls at different positions for a sharper attack. On **Vector Obsidian Pad**, automate **Vector X** and **Vector Y** slowly across a sustained chord. Use **Frame Blend** and **Wow** on **Tape Flute** to change the source mix and pitch drift.

## Preset and parameter names

The 42 Studio Synths share the same editor. Each ID below takes the `rt_bs_` prefix. For instance, the full name for PD Glass Keys is `rt_bs_pd_glass_keys`. Every patch has `gain_db`. The table lists its other controls.

| Engine | IDs | Parameters |
|---|---|---|
| String machine | `vintage_string_ensemble`, `dark_string_machine`, `ensemble_brass_strings` | `cello_16`, `viola_8`, `violin_4`, `brass`, `tone_hz`, `ensemble`, `release_s` |
| Tape keys | `tape_strings`, `tape_flute`, `tape_choir`, `tape_brass` | `blend`, `tone`, `age`, `wow`, `flutter`, `drive`, `release_s` |
| Phase distortion | `pd_glass_keys`, `pd_reso_bass`, `pd_hollow_pad` | `dcw1`, `dcw2`, `dcw_env_amt`, `line2_mix`, `cutoff_hz`, `chorus_mix`, `release_s` |
| Additive | `add_ice_pad`, `add_crystal_bell`, `add_spectral_organ` | `morph`, `tilt_db`, `odd_even`, `inharmonicity`, `formant_hz`, `decay_skew`, `release_s` |
| Vector | `vec_obsidian_pad`, `vec_drifting_glass`, `vec_hybrid_pluck` | `x_offset`, `y_offset`, `fm_index`, `cutoff_hz`, `resonance`, `chorus_mix`, `release_s` |
| Analog | `warm_poly_pad`, `dark_brass_poly`, `wide_unison_saw`, `acid_mono_bass`, `hollow_pwm_keys`, `sync_lead` | `cutoff_hz`, `resonance`, `drive`, `env_amt_oct`, `unison_detune_cents`, `chorus_mix`, `release_s` |
| FM | `fm_tine_keys`, `fm_glass_bell`, `fm_slap_bass`, `fm_brass_swell` | `mod_index`, `feedback`, `tone_hz`, `unison_detune_cents`, `lfo_hz` |
| Wavetable | `wt_evolving_pad`, `wt_growl_bass`, `wt_glass_keys` | `morph`, `warp`, `cutoff_hz`, `resonance`, `drive`, `release_s` |
| West Coast | `wc_vactrol_pluck`, `wc_folded_lead` | `fold_depth`, `fold_sym`, `tz_fm_index`, `lpg_decay_s`, `lpg_res` |
| Analog drum kit | `analog_drum_kit` | `kick_pitch_hz`, `kick_decay_s`, `snare_snappy`, `hat_decay_s`, `drive` |
| Score bass and FM | `analog_sub`, `reese`, `fm_pluck`, `glass` | `warm`, `grit`, `bright`, `tune_cents` |
| Score impact | `cinema_boom` | `grit`, `bright`, `tune_cents` |
| Score horn | `braam` | `grit`, `tune_cents` |
| Score resonators | `modal_wood`, `modal_metal`, `modal_glass` | `bright`, `tune_cents` |
| Score reverse swell | `swell` | `warm`, `bright`, `tune_cents` |

## Saving and automating

A [song lane](song-format.md) stores values in the units shown on the panel. This example starts with the cutoff at 2,400 Hz and the second oscillator line at 35%.

```json
{
  "id": "glass",
  "name": "Glass keys",
  "sounds": ["rt_bs_pd_glass_keys"],
  "patches": [{
    "sound": "rt_bs_pd_glass_keys",
    "params": [
      {"name": "cutoff_hz", "value": 2400},
      {"name": "line2_mix", "value": 0.35}
    ]
  }]
}
```

Automation uses a normalized dial position from 0 to 1. Its name combines the full sound ID and the short parameter name, such as `rt_bs_pd_glass_keys.cutoff_hz`. Retake maps the dial to the library parameter `phase_dist.cutoff_hz` using its logarithmic range.

The 32 timeline patches accept native parameter ramps while notes play. The 10 Score patches sample their settings at note onset. A change to a Score parameter takes effect on the next trigger. Score voices use the note schedule, pitch, velocity and duration. They do not consume the timeline instruments' pedal or touch lanes. For continuous changes over a sustained Score sound, use mixer automation.
