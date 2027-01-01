# Acoustic performance

Open an acoustic track's instrument window. The picture follows the notes being played. The keyboard shades notes beyond the usual playing range. More opens the additional controls available for that sound.

* Drag the pad while stopped to edit the draft. Undo restores both axes together. Apply commits the draft.
* To write automation, play the current take and start the drag over a clip on the instrument's track. Release to queue the two curves. Each axis is saved separately. Repeating patterns share the edit. The recorded change is heard when the edited take renders.
* Technique buttons select a replacement sound. Apply changes the track. Individual notes have no articulation field.
* Phrase plays three notes. Blood-sound uses a shared timeline for the phrase. Local physical models overlap single-note previews. The full lane can differ because surrounding notes affect resonance and articulation.
* In a section, drag an outside marker to change Width and use the minus and plus buttons for Players. Dot positions follow the player pan.
* On an armed track, the panel reads CC1, CC2, CC11, CC74, pitch bend, sustain, sostenuto and soft pedal. A sound only exposes the bindings it supports.

## Checking a sound update

The adapter keeps complete keys such as `rt_bs_solo_violin.gesture.pressure`. The control list comes from audio comparisons in the pinned engine. A parameter that only responds to other pitches or playing conditions may be absent. Solo Violin currently has no verified CC1 vibrato response.

Run the full acoustic comparison after updating blood-sound.

```sh
RETAKE_AUDIO=null RETAKE_MIDI=null RETAKE_ACOUSTIC_SWEEP=1 BLOOD_NO_VERDICT_CACHE=1 blood test --release --timeout 1200 instruments -k 'acoustic exhaustive'
```
