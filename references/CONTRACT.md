# Retake build contract (Step 0 + Release 1)

This file fixes the seams between packages. The lead owns it: report a needed change, do not edit it.

## Packages and dependency direction
| Folder | Package | Owns | May depend on |
|---|---|---|---|
| `song/` | `retake.song` | Types + JSON load/save/validate for song, rules, marks, takes, render and events files; Beats/Seconds/Db types; atomic file write | std |
| `mixer/` | `retake.mixer` | The permanent controls: ranges, plain words, held logic, `mixer.json` + `proposals.json` types and load/save, live DSP, transport | std |
| `engine/` | `retake.engine` | Oscillators, filters, envelopes, voices, per-note seeded RNG, dry lane rendering, event log | song |
| `checks/` | `retake.checks` | Loudness (BS.1770), true peak, clipping, silence, NaN, held-value check | mixer |
| `app/` | `retake.app` | The window (Blood UI) and audio device bridge | song, mixer |
| `cli/` | `retake.cli` | `retake open/next/check/offer/ask` | song, engine, checks |
| `songs/how-low-60s/` | `song.how_low_60s` | Example song: data + instruments, `main` renders its lanes | song, engine |

## Audio
48 000 Hz, stereo, interleaved f32 little-endian. Lanes are DRY: no level, pan, reverb, echo, pump or limiter from the song.
The live graph per lane is: low cut, tone, drive, punch, level, pan, pump, then sends (space, echo); master: reverb + echo returns, level, true-peak ceiling.
The app never compiles song code. A separate render process writes files; the app loads them and crossfades old to new.
The audio callback does not allocate, lock, or do I/O.

## Song folder
```
song.json            name, tempo (BPM), beats_per_bar, sections[], lanes[], patterns/notes
instruments/*.blood  sound code
mixer.json           every permanent control: {value, held, suggested?}. The app is its writer
proposals.json       mixer values the agent proposes; never applied to a held control
rules.json           sentence, measurement or null, limit, on
marks/NNN.json       one file per mark
takes/NNN/           snapshot of song.json + instruments (as *.blood.snapshot) + take.json; takes/current holds the number
`.retake/`            claim.json, check.json (work state of the tool, can be deleted)
cache/<take>/        render.json, events.json, <lane>.f32  (derived, can be deleted)
```
- `render.json`: `{engine_version, sample_rate, frames, lanes:[{id,name,file}]}`; write it LAST, by atomic rename: its presence means "render complete".
- `events.json`: `{events:[{id,lane,sound,at,beat,start_frame,end_frame,pitch,level,source}]}`. `at` is "bar.beat.sixteenth" (1-based); `source` is "file:line" of the code or data line that made the event.
- mark: `{id,state,take,range:{from,to,seconds:[a,b]},words,lanes[],events[],measured{},rules[],nearby_marks[],question?,answers?,reply?,summary?}`; states: draft, working, question, ready, kept, rejected, stuck.
- Every write is temp file + rename. A reader must tolerate a missing optional field.

## Scope and reach check
A mark has optional fields, absent in old files: `scope` ("moment", "sound" or "song"; absent means "moment"), `reading` (one sentence from the agent), `scope_by_person`, and `marked_sounds` ("lane/sound", set at the first `next`; it stays, so that an undo has the same reach). The command refuses `song`. If `scope_by_person` is true, it refuses another scope. A `sound` mark without a note counts as `moment`. `next` prints `scope`, `scope_by_person`, `reading` and `allowed`.

`check` runs "reach" after "lost sound". It compares each dry lane of the new render with the take in the claim.
- The samples must be equal outside the allowed frames. There is no threshold, because a render is deterministic.
- `moment`: the allowed frames are the marked range, plus the full length of each note that sounds in it. A new note counts if it starts in the range.
- After an earlier change of the same mark (an undo request), a new note also counts if it starts before the range and sounds in it.
- `sound`: the allowed frames are the notes of the marked sounds.
- A mono neighbor: a note that did not change can stop earlier or later, from the start of an allowed note.
- Notes outside the reach must also keep their data (length, level, pitch). Thus a change cannot hide under an allowed sound.
- A missing lane counts as silence. A change of tempo, meter or sections needs `song`.
- `events.json` has `stop_frame` for each note: the frame after its last sample.

An instrument renders one note from that note only. The seed comes from the lane, sound and position of the note. Thus a new pattern with the same notes at the same place sounds the same.

`offer` refuses if the scope is not the scope that `check` used.

### The scope menu of the window
A choice sets `scope` and `scope_by_person`. The window writes it through `retake.song.choose_scope`. The choice of the present scope changes nothing.

| State of the mark | Result of a choice |
|---|---|
| `working`, claimed | `scope_unconfirmed: true`. `check` fails until `retake scope MARK <that scope> "..."`. This failure does not count. `offer` refuses. |
| `working`, not claimed | Only the scope changes. |
| `kept`, wider | `working`, not claimed, with a `reply`. `earlier` gets the values of the live change. |
| `kept`, narrower | Retake takes the change back. Then `working`, not claimed, with a `reply`. |
| `question`, `ready`, `stuck`, `draft`, `rejected` | No menu. |

- The menu needs a `reading`. There is no menu while the mark asks for an undo.
- Narrower is possible if the change of the mark is the newest take, and no claimed mark is in work. All parts of the change must follow each other directly.
- The command accepts `song` only if `scope_by_person` is true and `scope` is `song`.

**Parts of a change.** `earlier` is a list of `{take, offered_take, summary?, scope?, scope_by_person, reading?}`, oldest first.
- An undo takes back the newest part only. The mark is then `kept` with the values of the part before.
- While an extension is not live, the last part counts as the live change. Its undo also ends the extension.
- "Drop" or "Dismiss" of an extension keeps the live change.
- A wider scope that goes back to the old scope before `next` also ends the extension.
- An undo request to the agent is for all parts. It clears `earlier`.

## Held
A person's touch sets `held`. `retake.mixer` exposes one pure merge function: (current, proposal) -> new state, where a held value never changes and a proposal for it becomes `suggested`. All agent-originated mixer changes go through it.

## Rules for all work
- Toolchain: the installed Blood 0.0.29. Do not download another.
- Read `blood guide` plus the topics you need before writing. `blood show`/`blood map` give exact signatures. Do not guess APIs.
- Edit only the folders assigned to you. Others work in this workspace at the same time, so check and test your own package by name; an error in another folder is not yours to fix.
- Tests must assert behavior with real numbers. Never weaken a test to pass. Report what fails or is unverified.
- No git commits, no network services, no global installs. `blood pkg add` for Blood's own packages is allowed.

## Wave 2: app and command line tool
Programs: `build/retake` (entry `retake.cli.main`) and `build/retake-app SONG` (entry `retake.app.main`). They share only files in the song folder. Neither calls the other, except that `retake open` starts the app.

**Mark life in Release 1** (states from PRD "Mark states"; rules measurement is Release 2)
1. App: creates a mark as `draft`; Enter sets `working` with `claimed` absent. Card: "Waiting for your agent".
2. `retake next`: waits for the oldest `working` mark without `claimed`, sets `claimed: true`, prints the PRD's JSON. It hands out one mark at a time. It records the held mixer values in `.retake/claim.json`.
3. The agent edits song.json and instruments/*.blood in place, only inside this song folder.
4. `retake check`: builds, renders the whole song to `cache/pending/`, runs compile + contract checks (no lost sound, no clipping, no broken numbers) + held check against `.retake/claim.json`. Plain result per check, exit 0 only if all pass. It writes `.retake/check.json` with a fingerprint of song.json + instruments.
5. `retake offer MARK --summary "..."`: refuses unless `.retake/check.json` passed for the current fingerprint. Snapshots take N, moves the render to `cache/<N>/`, sets the mark `ready`, then `go_live`: takes/current = N, mark `kept`. (User decision of 2026-12-27; the PRD says "nothing switches by itself".)
6. App: loads take N off the audio thread into the slot that does not play, then crossfades to it at the same position. Selection, typed words and playback stay. One notice line shows the summary. After the switch, the take from before goes into the other slot, level matched: `B` plays it.
7. Undo (`X` or the card) is `undo_mark`. The newest change goes back at once: the files and takes/current return to `mark.take`, the mark is `rejected`. An older change, or any undo while an agent holds a claimed mark, becomes `working` with a `reply` that asks for the undo.
8. `next` never waits for a decision. It finishes a leftover `ready` mark, and adds `undone`: the last 5 changes that the person took back.
- `retake scope MARK moment|sound "..."`: sets `scope` and `reading` of the mark in work. See "Scope and reach check".
- `retake ask MARK "..." --answer A --answer B`: sets `question`; the app writes `reply` and sets `working` with `claimed` cleared.
- `retake stuck MARK "why"`: sets `stuck`.
- `retake propose LANE CONTROL VALUE` (LANE `master` for the master): writes proposals.json. The app applies it through `merge`, then empties the file.
- mixer.json has one writer, the app. If the file changes from outside while the app is open, the app keeps its own state and writes it back.
- A song folder contains code. `retake open` and `check` build only trusted songs: trust is recorded outside the song folder by `retake trust SONG`. An untrusted song with a cache opens for playback only. The bundled how-low is trusted.
- Watching is polling with file times at about 4 Hz, never on the audio or draw path.

## Parameter curves: the picture shows what drives the sound
User decision: lanes and clips show the parameters that drive the code, such as pitch, expression, modulation and cutoff.

**Recording (engine).** An instrument records with `out.trace(name, unit, i, value)`, where `value` is the same variable that the DSP uses in that sample. Never a second formula for the picture. Recording never changes the audio: renders with and without it are bit-identical. The engine reduces each curve to few points within a stated error.
- Names with a fixed meaning in every song: `pitch` (Hz, after glide, vibrato and drops), `level` (0..1, the real envelope with note gain), `cutoff` (Hz). An instrument adds what matters for it: `wobble`, `vibrato`, `formant 1`, `drive`, `noise`. The order of the first call is the order of importance after pitch and level.
- `cache/<take>/curves.json`: `{curves:[{event, name, unit, source, chord_note?, points:[[seconds_from_start, value], ...]}]}`. `source` is the "file:line" of the trace call. Written before render.json. The app works without this file: it then draws plain blocks.
- `events.json` gets `clips:[{lane, pattern, start_frame, end_frame, source}]`, one per placed pattern, and `pitches` for chords.
- `retake next` adds to each marked event a short `params` list: name, unit, lowest, highest, value at the start and the end, and the source line.

**Drawing (app).** Closed lane: each note is one quiet ribbon, without text.
- Height in the lane = pitch (log scale, fitted to the range of that lane; glides and vibrato bend the ribbon; a chord draws all its notes).
- Thickness = level over time, so attack, decay and tail are visible.
- Shade from light to dark = the main modulation (cutoff if present, else the first extra curve).
- Unpitched drums: a centered shape with thickness = level; the sounds of one lane sit on their own fixed heights.
- A clip is a very faint area behind its notes. Its pattern name shows on hover, and when the lane is open.
Open lane: directly below its notes, one curve row for each parameter, 44 pt high, with name, unit and range at the left. At most four rows, in order of importance, and "more" for the rest. Pointing at a curve shows the value there; a click selects the note and shows the `source` line in the Code tab. A drag selects a box. A tap on M makes it a mark. The mark then has `param: {name, unit, low, high}`; without `low` and `high` it means every value. `retake next` passes `param` on and lists only the notes whose curve goes through the box (all notes of the range if none does).
The accent color means a mark, a change or a value that the person locked. A plain selection is neutral. The curves use the lane hue.

**User decision of 2026-12-27: a drag selects, M marks.** This differs from PRD.md, where a drag or a click opens the mark field. `references/ui-style.md`, section "Select first, then mark", has the rules.
Only visible notes become geometry, drawn as meshes. With 1,000 notes and all curves, 60 fps must hold.

## Note edits, lock and undo

**Data.** A note in `song.json` can have `hand: true` (the person edited it) and `off: true` (it makes no sound). The engine skips a note with `off`. A take from a hand edit has `hand: true` in `take.json`.

**Edit.** An edit changes a note in its pattern. It rewrites only the text of that note. The inverse edit carries the old text, so the old file comes back byte for byte.

**Command.** `retake hand SONG EDIT-FILE` does these steps.
1. It applies the edits to the files of the current take.
2. It renders. The instruments come from the current take, so there is no new program.
3. It makes a take and sets `takes/current`. If a take with the same files exists, that take becomes current.
4. It applies the same edits to the working `song.json`. If an agent changed that note, the values of the person win.
5. If an agent holds a claimed mark, `claim.take` and the `take` of the mark become the new take.
6. It removes renders of old hand takes. At most 4 stay. It keeps the current take, the compare take, the base takes of the claim and of open marks, and all other takes.

One gesture on several notes is one edit file and one take. The note in front comes first, so no note stands on another one between two edits. The undo sends the inverse edits in the opposite order.

The edit file is `{edits:[{pattern, before, after, restore?}], clips?:[{removed, added, restore?}], keep:[take]}`. `removed` and `added` hold `{pattern, bar, skip, bars}` for the lines of `arrangement`. If an agent changed the same lines, the clips of the person win in that track. An empty file only builds the render program.

**App.** The io task starts `retake hand`. It finds `retake` next to its own program. One run works at a time. Edits that arrive during a run go into the next run. The window shows the edit at once. If the run fails, the note goes back and one notice says why.

**Lock.** `retake check` has a check `locked`. Each locked note of the base take must sound at the same places in the song: same lane, sound, position and values. It must keep `hand: true`. A note with `off` must stay silent at its places. The name of the pattern does not matter. `retake next` marks locked events with `locked: true`. A changed instrument is allowed.

**Undo.** `Cmd+Z` takes back the newest change of this window: a slider move, a note edit, an unlock or a change by the agent.
