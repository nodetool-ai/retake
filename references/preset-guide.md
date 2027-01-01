# Choosing a sound in Retake

Start with the part the listener should notice. Choose one source for the bottom octave, then fit the kick around it. Audition two bars of the busiest section with the bass on. Keep notes, tempo and effects fixed, match perceived loudness, then change one sound at a time. Preserve hand edits and the person's mix.

Put each exact ID in the lane's `sounds` array in `song.json`. The first is the default. Set `sound` on each note when using several sounds. Built-ins work without editing the song's Band. A song's own implementation wins on a name collision.

## What to use when (Retake native vs `blood-sound`)

Retake ships two complementary instrument ecosystems side by side. Pick the right one up front instead of forcing an engine outside its sweet spot:

1. **Need interactive hardware editor panels (`Open ↗`), realtime knob tweaking, or parameter automation lanes?**
   Use the [Studio Synths editor](studio-synths.md) for all 42 Studio Synths, or choose one of Retake’s native panels. The [modulation matrix](modulation.md) adds eight macros to 17 native families. The native instruments include circuit-modeled vintage synths (`rt_moog_*`, `rt_juno_*`, `rt_prophet_*`, `rt_sh101_*`, `rt_tb303_*`, `rt_ms20_*`, `rt_obxa_*`, `rt_jupiter8_*`, `rt_odyssey_*`, `rt_solina_*`), `BL-303` (`rt_bl1_*`), `WT-1` (`rt_wt_*`), `DXXX` (`rt_epiano`, `rt_fm_bell`, `rt_clav`), `HammondX` B-3 (`rt_organ_jazz`, `rt_organ_full`), `CHOIRX` (`rt_choir_aah`, `rt_choir_ooh`), `STRATA` (`rt_strata_*`), `Sampler` (`rt_sampler_*`), and the 12 drum machines (`rt_808_*`, `rt_909_*`, `rt_606_*`, `rt_cr78_*`, `rt_dr110_*`, `rt_kr55_*`, `rt_sdsv_*`, `rt_linn_*`, `rt_dmx_*`, `rt_drumtraks_*`, `rt_kick_*`, `rt_snare_*`).
2. **Need studio-realistic acoustic instruments, pianos, brass/saxes, guitars, acoustic drums, world instruments, or procedural foley/SFX?**
   Use **`blood-sound` (`rt_bs_*`)** by default — it renders dry whole-lane at 48 kHz with full CC64 sustain pedal, sympathetic resonance, and legato slurs:
   - **Pianos & EP:** Start with `rt_bs_jazz_grand` (balanced studio 7-ft grand), `rt_bs_close_grand` (intimate), `rt_bs_felt_upright` (felt/lo-fi/indie), `rt_bs_modal_grand` or `rt_bs_waveguide_grand` (bright classical/pop), `rt_bs_rhodes_mk1` (Rhodes tines), or `rt_bs_wurlitzer_200` (Wurlitzer reeds).
   - **Brass & Sax:** Start with `rt_bs_trumpet`, `rt_bs_muted_trumpet`, `rt_bs_french_horn`, `rt_bs_trombone`, `rt_bs_tuba`, `rt_bs_brass_section`, `rt_bs_alto_sax`, `rt_bs_tenor_sax`, `rt_bs_bari_sax`, `rt_bs_scream_sax`. Switch to Retake's CHIMERAX (`rt_trumpet`, `rt_french_horn`, `rt_trombone`, `rt_tuba`) only when you specifically prefer coupled lip-valve attack transients, darker chamber color, or live continuous breath/vibrato MIDI monitoring.
   - **Guitars & Plucked Strings:** Always use `blood-sound` — acoustic/nylon/jazz/12-string/resonator/ukulele/mandolin/pedal steel/slide/single-coil/humbucker/high-gain/lead guitars, harps, harpsichord, koto, sitar, oud, dan tranh, pizzicato.
   - **Acoustic & Electric Bass:** Use `rt_bs_upright_bass`, `rt_bs_electric_bass`, `rt_bs_picked_bass`, or `rt_bs_fuzz_bass` for realistic stringed bass; use `rt_moog_bass`, `rt_juno_sub`, `rt_bl1_*`, `rt_wt_*`, or `rt_bass_808` for synth/electronic bass.
   - **Bowed Strings:** Use `rt_bs_chamber_strings` for ensemble pads/parts, and `rt_bs_solo_violin`, `rt_bs_viola`, `rt_bs_bowed_cello`, `rt_bs_erhu` for studio solo timbre. Switch to Retake's Cremona (`rt_violin`, `rt_cello`, `rt_double_bass`) when you want raw 192 kHz physical bow physics or shared-bow double stops.
   - **Acoustic, Jazz, Rock/Metal, Orchestral & Folk Drums:** Use `blood-sound` kits (`rt_bs_drum_studio_tight_*`, `rt_bs_drum_jazz_brush_*`, `rt_bs_drum_jazz_stick_*`, `rt_bs_drum_punchy_funk_*`, `rt_bs_drum_metal_*`, `rt_bs_drum_orchestral_*`, `rt_bs_drum_chamber_folk_*`). Use Retake's drum machines / modern / study kits for electronic, hip-hop, pop, and breakbeat grooves.
   - **Woodwinds, Mallets, Organs & Choirs:** Use `blood-sound` for orchestral woodwinds (`rt_bs_oboe`, `rt_bs_bassoon`, `rt_bs_clarinet`, `rt_bs_concert_flute`, `rt_bs_piccolo`, `rt_bs_harmonica`, `rt_bs_bagpipe`), mallets (`rt_bs_vibraphone`, `rt_bs_marimba`, `rt_bs_celesta`, `rt_bs_timpani`, `rt_bs_xylophone`, `rt_bs_tubular_bells`, `rt_bs_steel_drum`, `rt_bs_kalimba`), `rt_bs_pipe_organ`, `rt_bs_accordion`, and vocal sections (`rt_bs_choir_satb`, `rt_bs_solo_singer`, `rt_bs_throat_singer`). Prefer Retake for `rt_organ_jazz`/`rt_organ_full` (HammondX B-3 panel), `rt_choir_aah`/`rt_choir_ooh` (CHOIRX panel), `rt_shakuhachi`, `rt_taiko`, `rt_gong`, and `rt_singing_bowl`.
   - **Foley, Transitions & SFX:** Use `rt_bs_sfx_<id>` (143 procedural SFX presets) or call `sounds.render_sfx_by_id` in `instruments/band.blood`.

## `blood-sound` built-in catalog (`rt_bs_*`)

All 114 `blood-sound` catalog instruments plus 26 additional synths are available in **Add Track** and directly in `song.json` by prefixing the catalog ID with `rt_bs_`. The 10 Score presets read automation on note onset and do not consume pedal or touch lanes. Other built-in `rt_bs_*` catalog lanes render whole-lane dry (`dry: true`), honoring CC64 sustain, CC66 sostenuto, CC67 soft, CC1 vibrato, CC2/CC11 breath/expression, CC74 brightness, `from` pitch slides, and `vowel` (`a e i o u` on vocal models).

| Family | Count | Sound IDs (`rt_bs_<id>`) |
|---|---:|---|
| **Pianos** | 7 | `rt_bs_jazz_grand` `rt_bs_close_grand` `rt_bs_felt_upright` `rt_bs_modal_grand` `rt_bs_waveguide_grand` `rt_bs_rhodes_mk1` `rt_bs_wurlitzer_200` |
| **Horns** | 10 | `rt_bs_trumpet` `rt_bs_muted_trumpet` `rt_bs_french_horn` `rt_bs_trombone` `rt_bs_tuba` `rt_bs_brass_section` `rt_bs_alto_sax` `rt_bs_tenor_sax` `rt_bs_bari_sax` `rt_bs_scream_sax` |
| **Strings (Bowed, Plucked, Guitars, Basses)** | 36 | `rt_bs_chamber_strings` `rt_bs_solo_violin` `rt_bs_viola` `rt_bs_bowed_cello` `rt_bs_pizzicato_strings` `rt_bs_erhu` `rt_bs_upright_bass` `rt_bs_electric_bass` `rt_bs_picked_bass` `rt_bs_fuzz_bass` `rt_bs_acoustic_guitar` `rt_bs_nylon_guitar` `rt_bs_jazz_guitar` `rt_bs_coil_guitar` `rt_bs_single_coil_clean` `rt_bs_single_coil_quack` `rt_bs_neck_humbucker` `rt_bs_hollowbody_guitar` `rt_bs_bridge_crunch` `rt_bs_high_gain_guitar` `rt_bs_lead_guitar` `rt_bs_baritone_guitar` `rt_bs_extended_drop_guitar` `rt_bs_twelve_string_guitar` `rt_bs_resonator_guitar` `rt_bs_slide_guitar` `rt_bs_pedal_steel` `rt_bs_mandolin` `rt_bs_ukulele` `rt_bs_concert_harp` `rt_bs_folk_harp` `rt_bs_psaltery` `rt_bs_koto` `rt_bs_sitar` `rt_bs_oud` `rt_bs_dan_tranh` |
| **Woodwinds** | 9 | `rt_bs_clarinet` `rt_bs_oboe` `rt_bs_bassoon` `rt_bs_concert_flute` `rt_bs_piccolo` `rt_bs_recorder` `rt_bs_ocarina` `rt_bs_harmonica` `rt_bs_bagpipe` |
| **Mallets** | 12 | `rt_bs_marimba` `rt_bs_vibraphone` `rt_bs_xylophone` `rt_bs_celesta` `rt_bs_glockenspiel` `rt_bs_tubular_bells` `rt_bs_timpani` `rt_bs_hand_chimes` `rt_bs_handpan` `rt_bs_kalimba` `rt_bs_music_box` `rt_bs_steel_drum` |
| **Keys** | 6 | `rt_bs_felt_grand` `rt_bs_harpsichord` `rt_bs_pipe_organ` `rt_bs_tonewheel_organ` `rt_bs_accordion` `rt_bs_barrel_organ` |
| **Voices** | 10 | `rt_bs_choir_satb` `rt_bs_choir_cathedral` `rt_bs_choir_soprano` `rt_bs_choir_alto` `rt_bs_choir_tenor` `rt_bs_choir_bass` `rt_bs_choir_whisper` `rt_bs_solo_singer` `rt_bs_throat_singer` `rt_bs_vocal_tract` |
| **Synths** | 42 | [Studio Synths IDs and controls](studio-synths.md) cover analog, FM, wavetable, West Coast, string machine, tape, phase distortion, additive, vector, drum and Score patches. |
| **Hybrids, Found Objects & Plates** | 8 | `rt_bs_bowed_glass` `rt_bs_bowed_piano` `rt_bs_bowed_vibes` `rt_bs_brushed_bronze` `rt_bs_brushed_piano` `rt_bs_mug_struck` `rt_bs_mug_bowed` `rt_bs_mug_kit` |

**Acoustic & orchestral drum kits (`rt_bs_drum_<style>_<piece>`):** Choose **Studio Tight Kit**, **Jazz Brush Kit**, **Jazz Stick Kit**, **Punchy Funk Kit**, **Orchestral Percussion**, **Chamber Folk Percussion**, or **Metal Acoustic Kit** in **Add Track** (or address any of the 10 styles × 41 pieces dynamically via `rt_bs_drum_<style>_<piece>`, e.g. `rt_bs_drum_cinematic_kick`, `rt_bs_drum_jazz_brush_brush_sweep`).

**Procedural SFX (`rt_bs_sfx_<id>`):** Any of `blood-sound`'s 143 procedural SFX presets (impacts, whooshes, tactile UI, footsteps, cloth, mechanical, fire, rain/thunder, explosions, ambience) can be placed directly in `song.json` as `rt_bs_sfx_<id>` (for example `rt_bs_sfx_whoosh`, `rt_bs_sfx_reverse_whoosh`, `rt_bs_sfx_sub_drop`, `rt_bs_sfx_ui_click`, `rt_bs_sfx_rain_window`).

## Sound studies

Use **Add Track** to reuse any of the 176 sounds. The library covers twelve recordings, including two distinct Future Bass arrangements. The five individual Breakbeat drum sounds are also available beside the kit.

- **Bass** responds to the length of the key press. Try a short gate for a pulse or hold for a centered sustain. Add `from` to a note for a slide. Sub emphasizes the root, Bass adds body and Bite brings the upper harmonics forward.
- **Keys and synths** choose a sample for each note of a chord. Use `velocities` in pitch order to bring out an inner voice. Swell and Body have a gentler attack. For an articulated line try Pulse or Spark.
- **Drums** play through the end of the hit even on a short tap. Try the numbered variations on alternate accents.
- **Expression** follows editable CC11 points in the study patterns. A new lane starts with the preset's own envelope. Copy a pattern with its controllers to keep the original phrasing.

The eight banks below read their 48 kHz samples from `assets/suno/presets/collection/`. Only the selected instruments are loaded. Keep the whole `assets/suno/presets/` directory when moving the projects. The sample bank is excluded from Git. Breakbeat and Melodic Techno also have embedded factory sounds.

| Source | Add Track |
|---|---|
| Synthwave 108 | Dusk Kick, Dusk Kick II, Dusk Thump, Dusk Snare, Dusk Hat, Dusk Hat II, Dusk Hat III, Dusk Percussion, Dusk Sub, Dusk Bass, Dusk Bite, Dusk Keys Body, Dusk Keys Edge, Dusk Swell, Dusk Keys, Dusk Pulse, Dusk Lead, Dusk Spark, Dusk Fx |
| Minimal Tech 124 | Pin Kick, Pin Kick II, Pin Thump, Pin Thump II, Pin Clap, Pin Hat, Pin Hat II, Pin Sub, Pin Bass, Pin Bite, Pin Swell, Pin Keys, Pin Pulse, Pin Lead, Pin Spark |
| Future Bass 150 | Nimbus Kick, Nimbus Kick II, Nimbus Thump, Nimbus Clap, Nimbus Hat, Nimbus Air, Nimbus Hat II, Nimbus Percussion, Nimbus Sub, Nimbus Bass, Nimbus Bite, Nimbus Keys Body, Nimbus Keys Edge, Nimbus Guitar, Nimbus Strings, Nimbus Swell, Nimbus Keys, Nimbus Pulse, Nimbus Lead, Nimbus Spark, Nimbus Fx |
| Hyperpop 160 | Pixel Air, Pixel Kick, Pixel Kick II, Pixel Thump, Pixel Clap, Pixel Hat, Pixel Hat II, Pixel Percussion, Pixel Sub, Pixel Bass, Pixel Bite, Pixel Keys Body, Pixel Keys Edge, Pixel Swell, Pixel Keys, Pixel Pulse, Pixel Lead, Pixel Spark, Pixel Fx |
| Electro Funk 118 | Strut Kick, Strut Kick II, Strut Thump, Strut Thump II, Strut Clap, Strut Hat, Strut Hat II, Strut Percussion, Strut Sub, Strut Round, Strut Bass, Strut Pluck, Strut Slap, Strut Bite, Strut Wire, Strut Keys Body, Strut Keys Edge, Strut Swell, Strut Keys, Strut Pulse, Strut Lead, Strut Spark |
| Acid House 128 | Cell Kick, Cell Kick II, Cell Thump, Cell Snare, Cell Clap, Cell Hat, Cell Hat II, Cell Sub, Cell Bass, Cell Bite, Cell Fx |
| Future Bass Study 150 | Halo Kick, Halo Kick 2, Halo Thump, Halo Clap, Halo Kick 3, Halo Hat, Halo Hat 2, Halo Sub, Halo Bass, Halo Bite, Halo Guitar, Halo Keyboard Body, Halo Keyboard Edge, Halo Percussion, Halo Synth Body, Halo Synth Edge, Halo Texture, Halo Woodwinds |
| Trap 72 | Vault Kick, Vault Kick 2, Vault Clap, Vault Clap 2, Vault Hat, Vault Hat 2, Vault Hat 3, Vault Sub, Vault Bass, Vault Bite, Vault Keyboard Body, Vault Keyboard Edge, Vault Synth Body, Vault Synth Edge, Vault Texture |

## Neurofunk 172

| Add Track | Sound ID | Character |
|---|---|---|
| Piston Kick | `rt_nf_piston_kick` | Hard downbeat with a short sub tail |
| Rivet Snare | `rt_nf_rivet_snare` | Dense drop backbeat |
| Alloy Snap | `rt_nf_alloy_snap` | Lighter intro backbeat |
| Arc Hat | `rt_nf_arc_hat` | Bright open accent |
| Relay Tick | `rt_nf_relay_tick` | Short offbeat and ghost hits |
| Coil Bass | `rt_nf_coil_bass` | Smooth octave jumps |
| Vacuum Bass | `rt_nf_vacuum_bass` | Delayed swell under the kick |
| Rotor Reese | `rt_nf_rotor_reese` | Sustained rolling low end |
| Clutch Growl | `rt_nf_clutch_growl` | Rasping midrange attack |
| Notch Bass | `rt_nf_notch_bass` | Filtered bass dip |
| Prism Stab | `rt_nf_prism_stab` | Short pitched metal stab |
| Laser Reply | `rt_nf_laser_reply` | High syncopated response |

Keep all 25 samples in `assets/suno/presets/04_neurofunk_172/`. Play the bass patches around D#1 and D#2 and the stabs around A#3 to A#4.

## Tropical House 116

| Add Track | Sound ID | Character |
|---|---|---|
| Tide Kick | `rt_th_tide_kick` | Short round house kick |
| Cay Snap | `rt_th_cay_snap` | Dry backbeat snap |
| Shell Hat | `rt_th_shell_hat` | Bright offbeat hat |
| Palm Shaker | `rt_th_palm_shaker` | Soft sixteenth shaker |
| Lagoon Bass | `rt_th_lagoon_bass` | C2 to E2 with ducked attacks |
| Coral Pluck | `rt_th_coral_pluck` | FM mallet from A4 to A5 |
| Atoll Chords | `rt_th_atoll_chords` | C, D and Em chord stabs |

These presets use the local WAV bank at `assets/suno/presets/03_tropical_house_116/`. A song using these sounds requires the bank on the playback machine. Lagoon Bass swells below −4.44 dB. Play single C3, D3 and E3 notes for C major, D major and E minor on Atoll Chords.

## Melodic Techno 126

| Add Track | Sound ID | Character |
|---|---|---|
| Caldera Kick | `rt_mt_kick` | Deep swept kick |
| Flare Clap | `rt_mt_clap` | Wide short clap |
| Alloy Closed Hat | `rt_mt_hat` | Tight metallic ticks |
| Alloy Open Hat | `rt_mt_hat_open` | Long offbeat shimmer |
| Quartz Perc | `rt_mt_perc` | Short fill clicks |
| Undertow Bass | `rt_mt_bass` | Mono rolling sixteenths with bright accents |
| Prism Arp | `rt_mt_arp` | Stereo synth plucks |
| Ember Pulse | `rt_mt_pulse` | Short filtered downbeat |
| Mist Shaker | `rt_mt_shaker` | Fine stereo percussion |

Use sixteenths for rolling bass and arp notes. Prism Arp has separate A2 and A3 recordings. Undertow Bass plays a sustained sample for F1, A1, D2 and G2 when the gate exceeds three sixteenths. Short bass accents above +0.42 dB select brighter samples on F1, G1, A1 and D2. Each drum alternates between two recordings by event seed.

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
| Jazz quartet / ballad | 75–135 | `rt_bs_drum_jazz_brush_*` or `rt_bs_drum_jazz_stick_*` | `rt_bs_upright_bass` | Comp on `rt_bs_jazz_grand` or `rt_bs_rhodes_mk1`; lead with `rt_bs_tenor_sax`, `rt_bs_muted_trumpet`, or `rt_bs_vibraphone`. |
| Indie / neo-classical / acoustic | 70–120 | `rt_bs_drum_studio_tight_*` or `rt_bs_drum_chamber_folk_*` | `rt_bs_upright_bass` or `rt_bs_electric_bass` | Pair `rt_bs_felt_upright` or `rt_bs_close_grand` with `rt_bs_acoustic_guitar` and `rt_bs_chamber_strings`. |
| Funk / soul / R&B | 95–118 | `rt_bs_drum_punchy_funk_*` | `rt_bs_electric_bass` or `rt_moog_bass` | Stack `rt_bs_wurlitzer_200` or `rt_clav` with `rt_bs_single_coil_quack` and `rt_bs_brass_section` stabs. |
| Rock / metal | 110–175 | `rt_bs_drum_metal_*` or `rt_bs_drum_studio_tight_*` | `rt_bs_picked_bass` or `rt_bs_fuzz_bass` | Double-track `rt_bs_high_gain_guitar` / `rt_bs_bridge_crunch` with `rt_bs_lead_guitar` on top. |
| Orchestral / film score | 65–130 | `rt_bs_drum_orchestral_*` `rt_bs_timpani` | `rt_bs_tuba` `rt_double_bass` | Build strings with `rt_bs_chamber_strings` + `rt_bs_bowed_cello`, brass with `rt_bs_french_horn` / `rt_bs_trombone` / `rt_bs_trumpet`, winds with `rt_bs_oboe` / `rt_bs_clarinet` / `rt_bs_concert_flute`. |

## BL-303 bass

Add **BL-303 Bass** in the track picker or use any of the IDs below. Play one pitch at a time. Try C2 with a short gate, then set `"from": "C2"` on a G2 note for a slide. A MIDI velocity of 102 or higher accents the note, opening the filter and shortening its decay. Without MIDI velocity, a note gain of 0.8 or higher triggers the accent.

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

For shared processing, see the [Studio FX insert](studio-fx.md). The [audition workbench](../audition/README.md) compares dry sounds and exports analysis for each performance.

## Modelled synth banks

Use the prefix in the first column with a suffix from the last column. For example,
`rt_moog_wooden_funk` gives a short, percussive bass. The registers are starting points
in MIDI note numbers. See the [audition workbench](../audition/README.md) for matched comparisons.

| Prefix | Starting range | Character | Suffixes |
|---|---|---|---|
| `rt_moog_` | 32–52 | Bass | `bass`, `growl`, `round_sub`, `rubber_bass`, `wooden_funk`, `deep_pulse`, `overdriven_bass`, `hollow_square` |
| `rt_moog_` | 55–79 | Lead | `lead`, `singing_triangle`, `cream_lead`, `narrow_pulse`, `fifth_lead`, `glide_solo`, `saturated_saw` |
| `rt_moog_` | 48–76 | Plucks and keys | `muted_pulse`, `filter_pop`, `short_brass`, `dusty_keys`, `filter_fm_bell` |
| `rt_moog_` | 40–64 | Sequences | `berlin_sequence`, `acid_ladder`, `dark_motor`, `octave_bounce` |
| `rt_moog_` | 36–67 | Long tones and effects | `feedback_drone`, `broken_radio`, `slow_bloom` |
| `rt_juno_` | 48–76 | Chords and pads | `strings`, `pad`, `glass_pwm`, `inverse_pad`, `poly_brass` |
| `rt_juno_` | 48–76 | Keys | `pluck`, `felt_keys`, `funky_clav`, `rotary_organ`, `dry_reed` |
| `rt_juno_` | 36–55 | Bass | `sub`, `acid_bass` |
| `rt_tb303_` | 36–55 | Bass and slides | `deep_sub`, `rubber_slide`, `soft_square`, `long_arc`, `square_glide` |
| `rt_tb303_` | 40–64 | Resonance and accents | `acid_squelch`, `accent_scream`, `square_acid`, `resonant_chirp`, `electro_pluck`, `pin_drop`, `hot_step` |
