# Choosing a sound in Retake

Start with the part the listener should notice. Choose one source for the bottom octave, then fit the kick around it. Audition two bars of the busiest section with the bass on. Keep notes, tempo and effects fixed, match perceived loudness, then change one sound at a time. Preserve hand edits and the person's mix.

Put each exact ID in the lane's `sounds` array in `song.json`. The first is the default. Set `sound` on each note when using several sounds. Built-ins work without editing the song's Band. A song's own implementation wins on a name collision.

## Breakbeat 134

Add Track offers **Breakbeat Kit** (`rt_brk_kick`, `rt_brk_clap`, `rt_brk_ghost`, `rt_brk_hat`, `rt_brk_hat_open`), **Breakbeat Bass** (`rt_brk_bass`), **Breakbeat Clav** (`rt_brk_clav`) and **Breakbeat EP** (`rt_brk_ep`). The engine embeds five stereo drum pairs, 20 bass samples, eight clavinet plucks and ten electric piano roots. The piano sustains with crossfaded loops. Both keyboard presets map each chord tone to its nearest sample. The mono bass selects articulations by gate and level. Try A#1 at −3.5 dB for the downbeat, −5 dB for offbeats and A#2 at −2.5 dB for a pop.

## Starting points

Use the existing tempo for edits. BPM ranges are suggestions for new songs. Each drum column lists kick, backbeat and hat in order. Pick one of the proposed pitched sounds per role.

| Style | BPM | Drums | Bass | Hook or harmony |
|---|---|---|---|---|
| Future bass | 140–160 | `rt_kick_future` `rt_snare_future` `rt_hat_shaker` `rt_hat_trap_open` | `rt_wt_sub_reese` | Anchor chords with `rt_wt_supersaw_core` and widen upper voices with `rt_wt_supersaw_wide`. Sidechain to kick. |
| Trap | 130–155 | `rt_kick_trap` `rt_clap_trap` `rt_hat_trap` `rt_hat_trap_open` | `rt_bass_808` | Pair `rt_bass_808` with Tube `SAT` and kick sidechain. Answer with `rt_wt_ice_pluck` and `rt_wt_haze_pad`. |
| Lo-fi hip-hop | 70–95 | `rt_kick_felt` `rt_snare_dust` `rt_hat_silk` | `rt_moog_bass` | Play `rt_keys_tape` softly. Try a slightly late snare before adding reverb. |
| Hyperpop | 145–180 | `rt_kick_crush` `rt_clap_pop` `rt_hat_tick` | `rt_juno_sub` | Alternate `rt_wt_hyper` and `rt_wt_crystal`. Cut notes short to make room for edits. |
| UK garage | 128–136 | `rt_kick_knock` `rt_rim` `rt_hat_open` | `rt_juno_sub` | Swing short `rt_organ_jazz` stabs. Leave space between the kick and bass. |
| Liquid drum and bass | 168–176 | `rt_kick_knock` `rt_snare_break` `rt_hat_silk` | `rt_wt_reese` | Hold `rt_wt_glass` for a bar or longer so the slow attack blooms. |
| Neurofunk | 170–178 | `rt_kick_knock` `rt_snare_break` `rt_hat_tick` | `rt_wt_neuro` | Start the bass around C2. It generates an octave below. Answer with `rt_prophet_sync`. |
| Deep house | 118–126 | `rt_kick_club` `rt_clap_pop` `rt_hat_open` | `rt_moog_bass` | Play syncopated `rt_keys_tape` chords between kicks. |
| Peak-time techno | 130–145 | `rt_kick_crush` `rt_clap` `rt_hat_tick` | `rt_wt_acid` | Rest the bass on downbeats. Let the kick carry the low end. |
| Bass house | 124–130 | `rt_kick_club` `rt_clap_pop` `rt_hat_open` | `rt_wt_donk` | Use the donk as a short bass stab. Answer with `rt_juno_pluck`. |
| Drill | 135–150 | `rt_kick_knock` `rt_rim` `rt_hat_tick` | `rt_bass_808` | Slide into a few long notes and leave the `rt_grand_piano` sparse. |
| Synthwave | 90–115 | `rt_kick_club` `rt_snare_stack` `rt_hat_silk` | `rt_juno_sub` | Use `rt_juno_strings` under a single `rt_moog_lead` line. |

## BL-1 bass

Add **BL-1 Bass** in the track picker or use any of the IDs below. Play one pitch at a time. Try C2 with a short gate, then set `"from": "C2"` on a G2 note for a slide. A MIDI velocity of 102 or higher accents the note, opening the filter and shortening its decay. Without MIDI velocity, a note gain of 0.8 or higher triggers the accent.

| Character | Sound IDs |
|---|---|
| Acid and resonant | `rt_bl1_acid_line`, `rt_bl1_neon_squelch`, `rt_bl1_warehouse`, `rt_bl1_dark_current` |
| Sub and dub | `rt_bl1_rubber_sub`, `rt_bl1_deep_dub`, `rt_bl1_clean_sub`, `rt_bl1_cinema_sub`, `rt_bl1_stepper_root`, `rt_bl1_techno_sub` |
| Short and sliding | `rt_bl1_sub_stab`, `rt_bl1_808_glide`, `rt_bl1_roundhouse`, `rt_bl1_plucked_wire` |
| Moving and wide | `rt_bl1_metal_pulse`, `rt_bl1_reese_mono`, `rt_bl1_growl_wide`, `rt_bl1_soft_horizon` |
| Warm and keyed | `rt_bl1_tape_bass`, `rt_bl1_house_organ`, `rt_bl1_dusty_felt`, `rt_bl1_upright_felt` |

For a custom patch, call `retake.instruments.bl1.play(t, retake.instruments.bl1.Patch { flt_cut: 240.0, flt_res: 0.72 })`. The tempo-synced LFO and envelopes restart per note. The presets include filter drive, output drive and chorus. Use Retake patterns and mixer sends for sequencing, dynamics, delay and reverb.

## WT-1 by style

Choose a single row in **Add Track** or use its ID directly. Every patch responds to ordinary pitched notes. Play the chord yourself. None requires macro automation, a sequencer or an external plugin. With C4 as MIDI 60, the ranges below refer to the keys you play.

| Add Track | Sound ID | First move | When to switch |
|---|---|---|---|
| UK Garage Organ | `rt_wt_garage_organ` | Bounce single C2–C3 notes between kicks. Release early to separate the attacks. | For a longer moving low end, try DnB Roller. |
| DnB Roller | `rt_wt_dnb_roller` | Hold E2–B2 for half a bar. Use `from` on a slide. | Use `rt_wt_neuro` for a more aggressive midrange. |
| Nu Disco Pluck | `rt_wt_disco_pluck` | Play short offbeat C4–C5 triads. Also works as a deep house stab. | For a round single-note hook, try Tropical Mallet. |
| Tropical Mallet | `rt_wt_tropical_mallet` | Try a syncopated C4–C6 melody with rests. The strike decays even if held. | For a longer glassy trap answer, try `rt_wt_crystal`. |
| Lo-Fi Tines | `rt_wt_lofi_tines` | Spread a seventh chord across C3–C5. Let it drift for a beat or two. | Try `rt_keys_tape` for a softer FM color. |
| Hyperpop Chip | `rt_wt_chip_lead` | Use a single C4–C6 line with quick stops. Leave space around the vocal. | For polyphonic hooks, try `rt_wt_hyper`. |
| Trance Pad | `rt_wt_trance_pad` | Hold C4–C5 chords for a bar or more. Start before the intended swell. | Try `rt_wt_glass` if the saws mask a lead. |
| Future Bass Saw | `rt_wt_festival_saw` | Cut high C4–C5 chords into eighths. Start with two or three voices. | Try `rt_wt_future` for a softer entrance. |
| Supersaw Core | `rt_wt_supersaw_core` | Anchor the center of a supersaw chord stack (C3–C5). | Layer with `rt_wt_supersaw_wide` on upper voices. |
| Supersaw Wide | `rt_wt_supersaw_wide` | Wide 7-voice Future Bass chords with 5–12 kHz shimmer and LFO motion. | Pair with kick-keyed `COMP` sidechain and subtle `OTT`. |
| Ice Pluck | `rt_wt_ice_pluck` | Bright dark-trap icy bell/pluck across C4–C6. | Use `rt_wt_crystal` for shorter glassy hits. |
| Haze Pad | `rt_wt_haze_pad` | Warm octave-supported pad for intros and verses (C3–C5). | Switch to `rt_wt_glass` for thinner airy pads. |
| Sub Reese | `rt_wt_sub_reese` | Warm harmonic mono sub for Future Bass (C1–C3) with rich 2nd/4th harmonics. | Add Tube `SAT` for extra midrange grit. |

Both bass patches sound an octave below the key. Use one bass at a time. Trance Pad and Future Bass Saw also include a lower octave, so move low chord roots up before adding a sub. The [factory reference comparison](wt-comparison.md) describes the tuning and remaining differences.

## Adapt by ear

- **Kick disappears on smaller speakers** — try Knock for a higher, shorter body or Crush for more harmonics. Use Club to carry a steady pulse. Choose Felt when the click masks a quiet part.
- **Backbeat sounds thin** — try Stack for width and staggered attacks. Choose Break for a centered crack that clears quickly, Dust for a darker sound or Rim for a short percussive accent. Start with one. Check in mono before adding a second layer.
- **Low end smears** — shorten the 808 note, delay its entry slightly or switch the kick to Knock. Keep the 808 on a separate mono lane. Start around E1–B1. Use `from` for a slide and omit it for a fresh attack. A drum one-shot ignores pitch and gate.
- **Chords mask the drums** — shorten the gate or move the voicing up. Future has a wider, softer entrance than Hyper. Glass is a pad. Use Crystal for immediate glassy plucks.
- **Repeated hits feel mechanical** — vary hat levels and leave holes. Start ghost notes 8–14 dB below accents. The render seeds variation from the note ID. Prepared live keys reuse a hit.

For example, use a lane with `"sounds":["rt_bass_808"]` and a note like
`{"at":"1.2.1","len":3,"pitch":"F1","from":"C2","level":-5}`.
For more options in **Add Track**, use **Trap & Breaks**, **Club & Pop**, **Lo-Fi Kit**, **808 Bass**, **Tape Keys** or **Modern Synth**. Recheck the full arrangement before offering a take.

See the [dry drum comparison](drum-comparison.md) for measured attack, body, decay and brightness.
