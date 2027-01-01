# Song format

A song is a folder. You edit `song.json` (notes) and `instruments/*.blood` (sound).
The package `retake.song` (folder `song/`) reads and validates these files.

## Rules for an edit

1. Change the smallest thing that does what the mark asks.
2. Keep one note on one line. `events.json` points to that line.
3. Do not set the level, pan, reverb, echo or pump of a lane here. The mixer does that.
4. A pattern repeats. To change one moment only, copy the pattern, edit the copy, and split the placement.
5. Render after each edit. A bad file gives `song.json:LINE: field: problem`.

## song.json

Unknown keys are errors.

| Key | Meaning |
|---|---|
| `format` | `1` |
| `name`, `engine_version` | Text. The engine version is `"0.1.0"` |
| `tempo` | BPM, 40 to 240 |
| `beats_per_bar` | 1 to 12 |
| `sections[]` | `{name, bars}`. They follow each other from bar 1. Their sum is the song length |
| `lanes[]` | `{id, name, sounds[], patches?}`. `id` uses `a-z 0-9 _ -`. The first sound is the default |
| `lanes[].patches[]` | Optional [instrument window](instrument-panels.md) settings. Each `{sound, params[]}` applies to one declared sound on this lane. Each parameter is a unique `{name, value}` pair with a finite numeric value. Omitted controls use their factory values. |
| `patterns[]` | `{name, lane, bars, swing?, notes[]}` |
| `arrangement[]` | `{pattern, bar, times?}`. `bar` counts from 1. The pattern repeats `times` times. A trimmed clip is `{pattern, bar, skip?, bars}` |

A trimmed clip is `bars` bars long, and its pattern repeats until its end. `skip` leaves out that many bars at the start of the pattern. Use `times` or `bars`, not both. A note that starts outside the clip does not play. A note that is still on at the end of the clip stops there. If you split a trimmed clip, keep the correct `skip` for each part.

`swing` is 0 to 0.5. It delays sixteenths 2 and 4 of each beat by that part of a sixteenth.

## A note

| Key | Meaning |
|---|---|
| `at` | `"bar.beat.sixteenth"` inside the pattern, all from 1 |
| `len` | Length in sixteenths. It must end inside the pattern |
| `sound?` | One of the lane sounds |
| `pitch?` | `"F1"`, `"C#4"`, `"Bb3"`. A chord is `"F3 Ab3 C4"` |
| `level?` | dB for this note, -60 to 6. Default 0 |
| `from?` | Pitch where a glide starts (bass and voice) |
| `vowel?` | Voice only: `a e i o u` |
| `shift?` | Move the start by -0.5 to 0.5 sixteenths. Use it for 32nd-note rolls |
| `hand?` | `true`: the person edited this note. It is locked |
| `off?` | `true`: the note makes no sound. A note that the person deleted stays like this |

Two notes of the same sound must not start at the same place. A note with `off` does not count.

## Locked notes

A note with `"hand": true` belongs to the person.

- Do not change it, move it or delete it.
- Do not remove its `hand` or `off` key.
- Keep it at the same places in the song. The name of the pattern does not matter.
- You can copy a pattern to change one repeat. The copy must keep the locked notes.
- To change it, ask with `retake ask`.

`retake check` has a check `locked`. It fails if a locked note is not as the person left it.

## Render

    blood run --release song.how_low_60s.main -- songs/how-low-60s songs/how-low-60s/cache/001

The output is `<lane>.f32`, `curves.json`, `events.json`, and then `render.json`.
`render.json` exists only after a complete render.
A lane is 48 kHz stereo f32 and lasts one second longer than the song.
Takes and marks are in `takes/` and `marks/`. Use the functions of `retake.song` for them.
A take stores an instrument as `name.blood.snapshot`. Do not rename it.

## Derived files

`events.json` has `events` and `clips`. A chord has `pitches`, its MIDI numbers in the order of `song.json`.
A clip is one line of `arrangement`: `{lane, pattern, start_frame, end_frame, source}`.

`curves.json` shows the parameters that drove each note:

```json
{"event":"bass/wob2@13.1.1","name":"cutoff","unit":"Hz","source":"instruments/bass.blood:49","points":[[0.0,110.0],[0.021,128.4]]}
```

A point is `[seconds from the note start, value]`. Draw straight lines between points.
The error to the recorded value is at most 0.3% for `pitch`, 2% for other values in Hz, and 1% of the largest value for the rest. The values are recorded each millisecond.
`retake next` gives a short `params` list for each marked event: name, unit, lowest, highest, start, end and source.

## Event ids

An id is `lane/sound@bar.beat.sixteenth` (plus `+shift`), in song time.
The id seeds the noise of the note. A change to one note leaves all other sounds bit-identical.
If you move a note, its noise changes.

## Worked example

This is a complete valid song.

```json
{
  "format": 1,
  "name": "Two Bars",
  "engine_version": "0.1.0",
  "tempo": 140,
  "beats_per_bar": 4,
  "sections": [
    { "name": "Loop", "bars": 4 }
  ],
  "lanes": [
    { "id": "snare", "name": "Snare", "sounds": ["snare", "hat"] },
    { "id": "bass", "name": "Bass", "sounds": ["sub"] }
  ],
  "patterns": [
    {
      "name": "beat",
      "lane": "snare",
      "bars": 1,
      "swing": 0.3,
      "notes": [
        { "at": "1.2.1", "len": 2 },
        { "at": "1.3.2", "len": 1, "sound": "hat", "level": -8 },
        { "at": "1.4.1", "len": 2 }
      ]
    },
    {
      "name": "low",
      "lane": "bass",
      "bars": 2,
      "notes": [
        { "at": "1.1.1", "len": 6, "pitch": "F1" },
        { "at": "2.1.1", "len": 8, "pitch": "Ab1", "from": "F1" }
      ]
    }
  ],
  "arrangement": [
    { "pattern": "beat", "bar": 1, "times": 4 },
    { "pattern": "low", "bar": 1, "times": 2 }
  ]
}
```

The mark says: "no hat in bar 3, only there". Do these steps.

1. Copy `beat` to a new pattern `beat_no_hat`. Delete the hat line.
2. Replace the first placement with three placements:

```json
    { "pattern": "beat", "bar": 1, "times": 2 },
    { "pattern": "beat_no_hat", "bar": 3 },
    { "pattern": "beat", "bar": 4 },
```

3. Render. Only the sound of the hat in bar 3 changes.

If the mark says "no hats in this loop", delete the hat line in `beat` instead.
