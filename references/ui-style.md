# Retake screen style: quiet by default

The user looked at the first window and asked for a much cleaner screen with less clutter.


**Principle:** all sliders are hidden by default (user decision). At rest the screen shows the song. One click opens the sliders of one sound.

## Native studio and replay

These refinements take precedence over the earlier visual notes below.

- Keep the Retake glyph, song title, folder link and take details together in the header. Reserve space for the native window controls. Use the same cool panels, rounded controls and orange highlights across the timeline, console and mark cards.
- Use fine vertical peaks for the mix waveform. Preserve the high point of each column through zoom changes.
- Dim muted tracks and tracks excluded by solo. Keep note shapes, marks and selection outlines legible. When space runs out, show a scrollable range of whole tracks above the channel strip. Keep the range and arrow keys beside Mix.
- Completed marks have quiet outlines and hollow pins. Hover, focus or opening the mark restores the emphasis. Keep Replay and Remember available directly on kept cards.
- Replay places each take on a common beat ruler. The top waveform follows the marked tracks, the lower one follows the mix. A shared playhead and the orange mark extent keep comparisons aligned. Show tracks returns the comparison to its compact card. Offer three explicit choices beside Try three and leave the original live until the person chooses.
- Keep Love beside Mark on the selection. Store references and named examples in the Rules panel. Draw energy uses the full width and shows a bar-aligned target above the mix and arrangement. Send makes whole-song scope explicit.

## Light on dark glass (user decision of 2026-12-27: "it should look like the future")
This section wins over the sections below where they differ. The layout, the controls and the jobs of the colors stay.
- **Surfaces:** a deep blue-black background (cool white in the light theme). Bars and side panel are one step lighter. Menus, the mark field and the drag label float: a soft gradient, a thin edge, a shadow (`glass` in `app/theme.blood`).
- **Clips:** the lane hue falls from the top to the bottom of a clip. 7 pt corners. A track header is flat: only its 4 pt bar at the left has the hue (user decision of 2026-12-27).
- **Notes:** an upper edge that catches the light, and a glow of 6 pt in the hue of the note. A selected note glows more. The notes of a chord glow less, so their gaps stay visible.
- **Waveform:** fine columns on the neutral mix row. Keep individual transients visible.
- **Playhead:** a clean 1 pt line in the text color. No glow, no trail (user decision of 2026-12-27).
- **Transport:** a light play disc, the position in 28 pt light digits, and "Hold to mark" in orange, because it makes a mark. Below 1040 pt the display drops tempo and meter.
- **Groups of choices** (tabs, Now and Before): a groove with a raised key for the present choice. No square brackets.
- **Cards:** 12 pt corners with an edge. The open card is lighter. Its buttons are chips.
- **Sliders:** the light part of the rail goes from the default to the value.
- **Type:** medium weight for names, semibold for the song, light for the position. Rows of a menu start at the left.
- **Top bar:** the song name starts at 84 pt, to the right of the window buttons.
- **No buttons in the top bar on macOS** (user decision of 2026-12-27). The system keeps the upper part of the bar for moving the window, so a button there misses clicks. Settings, Export Song, the takes and the side panel are in the menu bar (`app/menu.m`). The bar shows only the song and the take. Linux and Windows have no native menu and keep the buttons.

## Studio layout (user decision of 2026-12-27: "a little bit more like Cubase or Logic")
This section wins over the sections below where they differ.
- **Top rows:** Sections (arrangement boxes, 24 pt), Bars (ruler with numbers and ticks, 24 pt), Marks (28 pt), Mix (72 pt). Their names stand in the track column.
- **Track header:** panel color, 4 pt color bar, track number, name with meter, then the keys (Arm or `+`, Mute, Solo). A key at rest has a quiet face and no outline. The name is level with the keys. The open track is brighter.
- **Clips:** a rounded box in the lane hue with a 15 pt name bar. The name loses the lane name. Notes stay below the name bar. A row under 44 pt has no name bar.
- **Grid:** bars and beats behind the notes. The step follows the zoom: at least 18 pt between lines.
- **Automation lanes:** the curves of an open track stand directly below it, 44 pt each, with a faint fill. Editable automation rows also show only for the open track. The small key under the track number shows their count and pins them open. The timeline and the playhead run through them.
- **Piano roll:** a double click on a clip, `P`, or Notes beside Mark. It uses the full width, shows one clip and shares note gestures with the arrangement. The keys stand in the track column and the bar ruler keeps the song's bar numbers. Drag the right edge to trim. Select a passage and tap `M` to write feedback in the header. A command for the timeline or the side panel closes the roll first.
- **Channel strip:** the sliders of the open track stand below all tracks. They are still hidden by default, and they never cut the timeline in two.
- **Transport:** to the start, play, Loop, then one field with bar.beat, time, tempo and meter. Zoom keys at the right.
- **Loop:** a band in the bar ruler.
- **Zoom:** pinch around the pointer; two-finger double tap = the section, then the whole song; two-finger swipe = move; G and H = out and in; Z = fit the selection or the song. A line at the top shows which part is on screen. During playback the view turns the page, but only if it showed the playhead.
- **Curve selection:** drag a box on a curve = a time and a value range. A flat drag = all values. A click = the note and its code line.

## Select first, then mark (user decision of 2026-12-27)
This section wins over the sections below.
- **A drag never makes a mark.** A drag in a lane, on the mix waveform or on a curve only selects. The range stays.
- **A click** on a note selects that note and shows its source line. A click on empty space clears the selection.
- **Tap M** (shorter than 250 ms) with a selection: the selection becomes a mark and the text field opens.
- **Hold M** (250 ms or longer), or press M with no selection: the mark is the time of the hold, in all lanes. It starts 1.5 s before the press. The Hold to mark button does the same.
- **Mark button:** it stands at the top right of the selection when no field is open. It does the same as a tap on M. It is 24 pt high and stays inside the timeline. For all lanes it stands inside the mix waveform. For a curve box it stands above or below the box.
- **Plain selection:** a 1 pt outline and a very light fill, both in the text color. Selected notes keep their lane hue and get a 1.5 pt outline in the text color.
- **Mark with an open field:** the same range and notes turn orange, with a 3 pt bar on the range.
- **Esc:** the first Esc discards the open mark and keeps the selection. Esc away from the text field keeps typed words as a draft. The second Esc clears the selection.

- **Mark field (user decision of 2026-12-27):** title, one text line, key hint. No suggested entries.

## Marks on the timeline (user decision of 2026-12-27)
- **Place:** the box stands on the object, not on the full track.
  - Notes: around the marked notes, 4 pt outside. Each note has an orange outline.
  - Parameter: on its curve, at the marked values. The marked part of the curve is orange. If the curve is not on the screen, the box stands around the notes.
  - Whole clip: around the clip. All lanes: from the waveform to the last track.
- **Time:** the box stays after the change is live. An undone mark has no box.
- **Strength:** done = thin line, very light fill. Not done = full line. Stuck = red. Open or under the pointer = 2 pt line, stronger fill.
- **Badge:** a 16 pt disc at the top right corner of the box, with a sign: number (waits), "..." (in work), "?", "!", check mark (done). The Marks row and the card show the same disc. On a clip it leaves the last 6 pt free for the trim edge.
- **Motion:** only a mark in work moves: its light breathes in 1.6 s, and a 3 pt line runs along its top. With "Reduce motion" of macOS the two are steady.
- **Pointer:** on a box, the card gets a ring and scrolls into view. On a card, the box gets stronger. A click on a badge opens the card. A press on the rest of the box works as if the box was not there.

## Move and trim clips (user decision of 2026-12-27)
This section wins over "Select first, then mark" for a press on a name bar or an edge.
- **Name bar:** a drag moves the clip by whole bars. A click selects the clip, so `M` marks it. Pointer: open hand, closed hand during the drag.
- **Edges:** the last 6 pt at each end trim the clip, never more than a quarter of it. This works on the name bar and below it. Below the name bar, a note at the edge wins. Pointer: left-right arrow.
- **Body:** a drag selects a range. The range can go past the end of the clip. Pointer: cross. On a note the pointer stays a hand with a finger.
- **Shift + drag** always selects.
- A moved or longer clip cuts what is under it, as "No overlap" in Logic. The label says how many clips it cuts.
- A clip stays in its track, because its pattern belongs to the sounds of that track. It stays inside the song.
- Clips that a selected range holds have a brighter name bar and move together.
- One gesture is one take and one `Cmd+Z`.

## Edit a note
This section wins over "Select first, then mark" for a drag on a note.
- A drag on a note edits it. A drag on empty space, on the waveform or on a curve selects. Shift + drag always selects. A drag never makes a mark.
- The first clear direction (more than 4 pt) decides: time, or pitch. For a sound without pitch, up and down set the level.
- The right edge sets the length. Its hit area is 6 pt, and never more than a third of the note.
- **Several notes:** what the selected range highlights moves together. A drag on one highlighted note changes all of them: time, length, or pitch. Pitch changes only notes with a pitch. Level changes only notes without one. A clicked note moves alone.
- A group keeps its spacing. It stops when one of its notes is at the edge of its pattern, and the label says so. After the move, only the moved notes stay selected.
- One group move is one take and one `Cmd+Z`.
- A note narrower than 8 pt is not edited alone. In a selected range it moves with the others. The hit area of a note goes 4 pt above and below it.
- During a drag: the note is at its new place in its lane hue. A pale copy stays at the old place. All repeats move. One small label shows the change and the number of places.
- The pointer is a hand on a note and a left-right arrow on its right edge. The UI library has no move shape.
- Locked note: one orange dot above its left end. No dot if the note is narrower than 8 pt. The outline and the hue do not change.
- "Unlock" stands next to the Mark button, only when the selected note is locked.
- No toolbar, no tool mode, no new panel.

## Scope menu
- The card of a mark shows the sentence of the agent. Below it, one quiet text button names the scope: "Only here", "This sound everywhere" or "The whole song".
- Nothing shows before the agent sent a sentence. The mark field does not change.
- The sentence and the button are on the open card, and on the card of a mark in work.
- The menu opens below the button, inside the card. It has the look of the take menu.
- A check mark in the text color shows the present scope. The menu does not use orange.
- A click outside or `Esc` closes the menu. The click does nothing else.
- On open, the keyboard goes to the present scope. `Tab` goes to the next choice, and `Enter` chooses.
- A choice that is not possible is not in the menu.

## Mixer

- Keep the arrange view quiet. A closed track shows its color bar, number, name, live meter and keys. Click its name or press Enter to show its controls below all tracks. Shift-click keeps other tracks open. Use a solid dot for a held value and a hollow ring for a suggestion.
- **Mixer** in the transport, F3 and **View → Mixer** on macOS switch the timeline area to the console. Keep the transport in place. X stays Undo.
- Give each track at least 146 pt. Page tracks with ‹ and › and show the visible range. Pin the master to the right. Use the same geometry for drawing, hit testing and the insertion line.
- Start a strip with the 4 pt lane hue, number and name. Align eight slots across strips. Follow with Space, Echo, Pan, a long vertical fader with its meter alongside, the value and Record, Mute and Solo. The fader, its value and Mute share the center line. A key at rest has a quiet face and no outline. The master shows loudness, peak and limiter reduction in place of sends and pan.
- Keep the palette in the header. Each slot has power, name, a menu and remove. An insert is a rounded chip with its name at the left. Only the first empty slot shows `+`; the others stay blank until the pointer is on them. An empty slot opens the insert menu. Show a short label at the pointer and a line at the destination after 4 pt of movement. Offer the same actions through menus. Esc or a drop outside cancels.
- Use neutral surfaces and 4.5:1 text contrast in both themes. Save the orange accent for held and suggested values. Leave room around the 0 dB label on short faders. Use live boxes for meter bars.
- Each plugin opens in a native window titled with the strip and instance, such as **Bass · COMP 2**. Share the same graph, dial, power, caption and meter designs on every strip. Cyan shows live signal. Draw a spectrum only in an open EQ window. Keep Reverb and Limiter on the master, separate from the movable inserts.

## Surfaces
- Two surfaces: the background, and one panel color for track headers, ruler, top bar and transport.
- Hairlines in only three places: mixer to timeline, lanes to lower area, timeline to side panel. Low contrast.
- Separate everything else with space, on an 8 pt grid. Left edges line up: song name, lane names, Master, Play all start at x = 16.

## Timeline
- Blocks: low contrast, 3 pt corner radius, 20 pt high. Waveform: smooth filled shape, low contrast.
- The accent marks only a changed stretch or a mark. A plain selection is neutral. Never color a whole lane by default.
- Playhead: 1 pt, in the text color. Section names: text only, no band.
- Pins: 18 pt, number centered.

## Lower area
- Keep the arrange controls compact. The closed master shows its label and loudness. A click opens its sliders. Insert editing belongs in plugin windows.
- Give Moment a line for the title and code only when there is a selection. Leave the remaining space to the tracks.

## Side panel, bars
- In a wide window, show the side panel only when the song has marks or the person opens it. Otherwise the timeline takes the full width.
- Keep **Tracks** and **Mixer** last in the transport, so the keys stay at the same place in both views. Both views share the selected track.
- Keep Marks, Takes, Rules and Code in one row, including in the narrow drawer. In Takes, keep playback and restore controls above the scrolling list. Label the current take and the preview separately. Selecting a take only previews it. Require a separate confirmation to restore the song or one named track.
- Active tab in text color, the others muted. No tab boxes.
- A mark card is words plus one state line. Buttons show only on the open card. Only the card that needs a decision gets a tint.
- With no marks, one muted sentence.
- Top bar: song name, take, Export as plain text. No theme button: follow the system.
- Transport: play icon, clock, tempo (muted), and Hold to mark as the only filled button on the screen. A/B shows only when there is a take to compare.

## Limits that stay
Text contrast 4.5:1, click targets 24 pt, visible keyboard focus, state never by color alone. Every slider is reachable by keyboard: arrows move between lanes, Enter opens, Tab goes through the sliders.

## Notes show their parameters
User decision: clips show what drives the code. See "Parameter curves" in CONTRACT.md. Closed lanes use shape only (height, thickness, shade) and no text. Names, units and numbers appear in the open lane or on hover.

## Color
User decision: more color, with good practice. Color has three jobs, and each hue has only one of them.

**1. Lane identity.** Each lane has one hue, in this fixed order, never by rank or by what is visible:
| Lane | Hue | Dark (on #0a0d13) | Light (on #f6f8fc) |
|---|---|---|---|
| 1 | blue | #338ced | #257de0 |
| 2 | aqua | #00a888 | #008f79 |
| 3 | violet | #9887ef | #6a4ce2 |
| 4 | magenta | #e24d8b | #d1487f |
| 5 | green | #0aac23 | #3d8a00 |
| 6 | cyan | #00b9d9 | #0081a1 |
| 7 | orchid | #c77dec | #9b44b6 |
| 8 | olive | #b1ba3a | #7c8200 |
| 9 | periwinkle | #7f9bff | #4a5ebd |
| 10 | mint | #43d6a4 | #00734a |
| 11 | rose | #f8779b | #ab2252 |
| 12 | sky | #6ac2f9 | #22699f |
| 13 | lilac | #de9bf1 | #914989 |
| 14 | lime | #89d15e | #296e25 |
| 15 | slate | #97c6c8 | #4a6f76 |
| 16 | lavender | #c5bef9 | #775fa7 |

The order is tested for contrast (3:1 or more) and color blindness between neighbors. Do not change one value alone; test the whole set again.
- Uses the lane hue: notes, a 4 pt bar left of the lane name, the level meter, the curves of the open lane, the clip area (15% to 7.5% dark, 9% to 4.5% light).
- Shade inside a note stays in its hue. Dark theme: from 80% hue on the background up to the hue mixed with 36% white. Light theme: from the hue to the hue mixed with 35% black. Every step keeps 3:1.

**2. Accent orange** (#ff9f43 dark, #a84a00 light): a mark, or a value that you locked. It is never a lane color. Yellow and red are too close to it, so no lane uses them. A plain selection does not use it.
- The app also uses orange for a suggested value, for a lost sound device and for the name of an older take that plays.
- To a person with red-green color blindness, orange and green look alike. A selected or marked note therefore also gets a 1.5 pt outline in the text color. A marked range also gets a 3 pt bar.

**3. State.** Only `Stuck` and a failed rule are red (#eb6263 dark, #c43133 light), always with an icon and a word. All other states use words and pin shapes.

**Neutral on purpose:** all text, the waveform, the playhead, sliders, section names, buttons, lines. Lane names stay in the text color; the bar beside them carries the hue.
