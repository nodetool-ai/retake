# The synth modulation matrix

Open a native synth track, then click **Matrix** beside **Audition**. Click **Panel** to return to the instrument. Both views edit the same patch. Press a key or play the song while editing. **Apply** saves the patch. **Reset** resets the entire preset, including the front panel.

The matrix works with MoogX, Juno-X, Prophet-X, SH-101, TB-303, MS-20, OB-Xa, Jupiter-8, Odyssey, Solina, DXXX, HammondX, WT-1, BL-303, CHOIRX, STRATA and 808 Bass. It runs in Retake's built-in note renderer for panel auditions, live draft playback and rendered songs. The standalone WebCLAP synth player and the separate blood-sound Studio Synths do not load these routes.

## Try it

1. On a MoogX bass, raise **Macro 2** for weight and **Macro 3** for a stronger attack. Both start at zero.
2. On a held Juno-X chord, raise the depth of row 9 to 35% and turn **Sine** down to 0.3 Hz. The chord pans slowly. Set the depth back to zero to stop it.
3. On an SH-101, change row 9's source to **Macro 1**, its destination to **Drive** and its depth to 30%. Turning Macro 1 now changes tone and drive together.
4. To animate a macro, right-click its knob and select **Add automation lane**. Draw a ramp across a held note.

Drag a knob or the center of a selector vertically. Click the arrows to step through choices. Drag depth horizontally. Negative depths invert the source. Hold **Shift** for smaller steps, double-click to reset one control, or use **Undo** to roll back one gesture. Choose **Off** to disconnect a route without losing its depth.

## Signals

Eight macros feed the first eight routes in order by default. Rows 9–14 start with a sine LFO, triangle LFO, envelope follower, note velocity, keyboard position and mod wheel (CC1). Their depths start at zero. Rows 15 and 16 start off. Any source can feed any of the 16 routes.

Each route goes to one of eight processors after the synth voice and before the track mixer. The destination names refer to these shared processors. The model's own oscillator, filter and envelope settings remain on its front panel.

| Default macro | Destination | What positive depth does |
|---|---|---|
| 1 | Tone | Lifts high frequencies above 3.2 kHz |
| 2 | Weight | Boosts bass around and below 160 Hz |
| 3 | Attack | Emphasizes transients detected in the voice |
| 4 | Drive | Adds soft saturation |
| 5 | Focus | Emphasizes upper mids between 780 Hz and 3.2 kHz |
| 6 | Width | Widens the stereo image and adds a short side signal for mono sources |
| 7 | Pan | Favors the right channel. Negative depth favors the left |
| 8 | Level | Raises gain. At −100% depth a full macro mutes the voice |

The LFOs restart on each trigger. A chord triggered as a single event shares the matrix, with its first pitch and velocity supplying keyboard position and dynamics. Without a recorded velocity, the velocity source uses note gain. The follower reads the dry synth output. Routes to the same destination add together, then clamp to ±100%. The matrix updates every 64 frames at 48 kHz and smooths changes between updates.

## Song settings

Within a lane's `patches` array, this patch applies a slow pan and gives the mod wheel control over tone.

```json
{
  "sound": "rt_juno_strings",
  "params": [
    {"name": "mod_sine_hz", "value": 0.3},
    {"name": "mod_9_depth", "value": 0.35},
    {"name": "mod_14_target", "value": 0},
    {"name": "mod_14_depth", "value": 0.55}
  ]
}
```

| Setting | Range |
|---|---|
| `mod_macro_1` through `mod_macro_8` | 0–1 |
| `mod_sine_hz`, `mod_triangle_hz` | 0.01–40 Hz |
| `mod_N_source` | 0 off, 1–8 macros, 9 sine, 10 triangle, 11 envelope, 12 velocity, 13 key track, 14 wheel |
| `mod_N_target` | 0–7 in the destination table's order |
| `mod_N_depth` | −1 to 1 |

Replace `N` with 1–16. Automation uses the sound ID followed by a dot and the setting name, such as `rt_juno_strings.mod_9_depth`. Automation values are normalized. For depth, 0.5 means zero.
