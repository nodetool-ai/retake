# Retake handover · Suno studies and native sound design

29 December 2026 · Local branch `main` · Base commit `8abf860`

**The native recreations still sound too different from the originals.** The goal is a convincing result with editable Retake instruments. Start with **Prism Current, bars 51–54**. Check the hook in isolation before changing the master or generating more songs. The user has not evaluated the latest revision yet.

## Listen first

Open the [local comparison player](build/stem-studies.html) from this checkout. On macOS, run `open build/stem-studies.html`. Use the jump button and switch at the same timestamp. The eight previews are embedded. Playback gains target −19 LUFS.

| Button | What plays | What to listen for |
|---|---|---|
| Suno | Sum of the fixed-tempo MP3 stems | Reference timing and timbre. The original Suno master can sound different. |
| Hybrid | Suno melodic audio over Retake drums and bass | Compare against Suno to judge the rhythm section. |
| Native | Retake notes and instruments throughout | Compare against Hybrid to judge the recreated melodic parts. |
| First pass | Earlier all-synth reconstruction | Check whether the revision improved the sound. |

The selected originals are **Retake Study Future Bass** (1:58) and **Retake Study Trap** (2:03) in the signed-in Suno workspace. The [local preset room](build/preset-room.html) contains their private links. Two included downloads were used. Reuse the archives in `~/Downloads` to avoid another extraction.

| Project | Source archive | Grid and listening point |
|---|---|---|
| [Prism Current](songs/prism-current/song.json) | `Retake Study Future Bass Stems (150BPM).zip` · 8 stems | 150 BPM · 75 bars · 11 lanes · bar 51 at 1:20 |
| [Cold Orbit](songs/cold-orbit/song.json) | `Retake Study Trap Stems (72BPM).zip` · 5 stems | 144 BPM double-time · 75 bars · 8 lanes · bar 33 at 0:53.33 |

## Where to edit

Both folders contain a score in `song.json`, lane and master settings in `mixer.json`, and song-specific patches in `instruments/band.blood`. The two Band files are independent. Changing a factory preset may have no effect on a song-local voice.

- **[Prism Current Band](songs/prism-current/instruments/band.blood)** uses WT-1 `veil` on four hook lanes, `drift` on two keys lanes, `body` on bass and `glint` on stabs. The air lane uses `rt_wt_chip_lead`. The kick is `rt_kick_knock` and the kit uses Stack and two hats.
- **[Cold Orbit Band](songs/cold-orbit/instruments/band.blood)** uses `glint` on three hook lanes, `drift` on two keys lanes, `rt_bass_808` on bass, and local `deep_hit` and `snap` drum patches. The kick now settles near 50 Hz. The earlier kick was around 70 Hz.
- **Shared instruments** live in [builtins](instruments/builtins.blood), [WT-1](instruments/fablesynth.blood) and [modern drums and 808](instruments/modern.blood). See the [agent preset guide](references/preset-guide.md), [Serum comparison](references/wt-comparison.md) and [drum comparison](references/drum-comparison.md). Serum was a design reference. The native projects run without Serum or Suno audio.

## What changed and what remains

The first transcription forced notes into inferred scales, snapped the groove to the grid and reduced Trap’s overlapping synth parts to one voice. The revision tracks several spectral peaks independently, estimates bass pitch over a longer window, applies small drum timing offsets and uses dedicated WT-1 patches. A strong harmonic can still be mistaken for an independent note, and the numbered hook lanes can exchange musical roles.

1. **Check the voicing.** Loop bars 51–54 of Prism Current. Solo the Suno Synth stem, then solo `hook0` through `hook3` together in Retake. Check the lowest sustained note, top line, inversions, repeated attacks and releases. Correct pitches and ties before tuning oscillators.
2. **Match the movement.** The four hook lanes share one static patch. Compare attack, brightness through a chord, stereo width, mono sum and recovery after each kick. Try a stable center voice and separately shaped upper voices. Change one variable at a time.
3. **Check the rhythm section.** Compare Suno with Hybrid on the same loop. In Cold Orbit start at bar 33. Check the 808 slides, kick decay, backbeat placement and hat subdivisions. The Trap grid deliberately doubles the archive BPM.
4. **Verify by listening.** Compare the revised native bounce with the current one at equal perceived loudness, on the loop and in the full arrangement. Check for clicks, missing notes, mono cancellation and clipping. Save a separate candidate until the user prefers it. Bar-level energy and spectral similarity alone missed audible errors in the first pass.

## Open and verify

Run from the root of this checkout. The installed skill may point at a different copy. Read [SKILL.md](SKILL.md) for the mark and take workflow and [song format](references/song-format.md) for note syntax. Retake executes song code. If a folder is untrusted, have the user review and trust it before opening. Preserve any active mark.

```sh
export PATH="$HOME/.blood/bin:$PATH"
build/retake open songs/prism-current
build/retake open songs/cold-orbit
```

For engine changes, use Blood 0.0.25 and run the following sequentially. The app can export WAV from the current mix. Reopening a trusted project renders edits when no mark is active.

```sh
blood check
blood test
blood build --release retake.cli.main -o build/retake
blood build --release retake.app.main -o build/retake-app
```

The earlier full suite reported 473 passes before the song revisions. The revised projects rendered offline, all four variants passed isolated compile checks, and a focused test checked the six local voices for finite, audible output. The workspace suite does not automatically test these new song folders. The temporary transcription, analysis and bounce scripts were absent at handover. The saved projects and original archives remain available. The comparison player is a snapshot and needs new audio embedded after edits.

## Preserve the work

- The working tree includes uncommitted changes across the app, CLI, engine, instrument bank and docs. Both native song folders are untracked. A fresh clone of the base commit will not reproduce this session. Avoid a blanket reset or staging unrelated edits, especially `songs/how-low-60s` and `songs/slipstream`.
- For either slug, `build/<slug>.mp3` and `build/<slug>.zip` are the revised native preview and project. `-first.zip` contains the first pass under the **same project path**. Extract it elsewhere. All six archives passed integrity checks and the native ZIP contents matched the working files at handover.
- `build/<slug>-hybrid.mp3` and `build/<slug>-stems.zip` are the hybrid preview and project. Each hybrid ZIP includes `audio/lead.wav` and `audio/layers.wav`. These are grouped melodic stems. The separate originals remain in Downloads.
- `build/` is ignored. Back up the player, archives and previews privately before cleaning it. Keep Suno audio and private links out of public commits. No push was made.
