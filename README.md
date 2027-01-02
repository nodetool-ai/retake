# Retake

[![Watch the launch video: one note, three ways](docs/img/one-note-play.jpg)](https://nodetool.ai/retake/#film)

```sh
curl -fsSL https://nodetool-ai.github.io/retake/install.sh | sh
```

Code-first music studio written in [Blood](https://blood-lang.org), for macOS and Linux (Windows is experimental). Your agent writes every song as a program. The notes, the instruments and even the singing voice are code, with no samples. You listen and mark a moment, your coding agent changes the code behind it, and you hear the change while the song plays. `B` plays the version from before, `X` takes the change back.

[Play 51 instruments and drum kits live](https://nodetool-ai.github.io/retake/play.html) · [Listen to all 29 instruments](https://nodetool.ai/retake/instruments.html) · [Watch the launch video (47 s)](https://nodetool.ai/retake/#film) · [Hear a real mark, before and after](https://nodetool.ai/retake/#hear)

## Install

Tell your coding agent:

> Install Retake from https://github.com/nodetool-ai/retake and open it.

Or use the terminal, then start a new agent session and say "open Retake":

```sh
curl -fsSL https://nodetool-ai.github.io/retake/install.sh | sh   # macOS, Linux
irm https://nodetool-ai.github.io/retake/install.ps1 | iex        # Windows, in PowerShell
```

The installer downloads the [latest stable desktop release](https://github.com/nodetool-ai/retake/releases/latest), checks SHA-256, extracts into a new writable `~/retake` folder and links the agent skill. **No Blood, Git or compiler is needed** for new projects, bundled examples, built-in instruments, editing, mixing or export. To open the example directly, run `cd ~/retake` followed by `build/retake open songs/how-low-60s` (Windows runs `.\build\retake.exe open songs/how-low-60s`).

| Platform | Release archive | Runtime |
|---|---|---|
| Apple silicon | [macOS arm64](https://github.com/nodetool-ai/retake/releases/latest/download/Retake-macos-arm64.tar.gz) | macOS 15 or newer |
| Linux | [x64](https://github.com/nodetool-ai/retake/releases/latest/download/Retake-linux-x64.tar.gz) · [arm64](https://github.com/nodetool-ai/retake/releases/latest/download/Retake-linux-arm64.tar.gz) | Ubuntu 24.04 or compatible desktop, Vulkan driver, Wayland or X11, desktop audio and Zenity. The archive includes wgpu-native. |
| Windows x64 | [Windows](https://github.com/nodetool-ai/retake/releases/latest/download/Retake-windows-x64.zip) | Windows 10 or 11, experimental |

For a manual install, verify the archive against [SHA256SUMS](https://github.com/nodetool-ai/retake/releases/latest/download/SHA256SUMS) and extract the whole folder. The binaries are unsigned. Set `RETAKE_VERSION` to an exact release tag to pin a version or install a prerelease. If no release is available, the installer stops before installing any build tools.

### If the system blocks launch

The CLI, studio and renderers can each trigger a publisher warning. A checksum verifies the download against the release manifest. It does not certify the publisher. Only proceed if you trust the release.

- On macOS, review the warning under **System Settings → Privacy & Security**. Apple describes [how to approve a trusted app](https://support.apple.com/en-us/102445).
- On Windows, review **Windows Security → App & browser control**. If organizational policy or Smart App Control blocks the executable, consult your administrator or use a source build.
- On Linux, check the desktop dependencies above and use a filesystem that permits execution.

Leave security protections enabled. If the installer already extracted the files, run `build/retake help` from that folder after resolving the warning, then open the example.

### Custom instruments and source builds

Changing notes, patches or the instrument IDs in `song.json` uses the shipped renderers. Adding or editing Blood files in a song’s `instruments/` folder requires Blood 0.0.29 and the platform build tools. Keep the folder intact for each example. Extra sample libraries still need their own audio files.

For a development checkout set `RETAKE_INSTALL=source` before running the installer, or run `sh docs/install.sh --source` in a checkout (`pwsh docs/install.ps1 -FromSource` on Windows). This installs Blood, fetches the pinned dependencies and builds locally. Use Git and the Xcode Command Line Tools on macOS, Clang 19 or newer and the desktop development packages on Linux, or Git, Clang and Visual Studio Build Tools with the Windows SDK on Windows.

### Portable Clang on Windows

If Winget or the MSI installer stalls, download the Windows x64 `clang+llvm` archive in `.tar.xz` format from [LLVM releases](https://github.com/llvm/llvm-project/releases). Extract the entire distribution under `%LOCALAPPDATA%\Programs\LLVM`, with `bin\clang.exe` directly inside. In PowerShell, check the path and run the Retake installer again.

```powershell
& "$env:LOCALAPPDATA\Programs\LLVM\bin\clang.exe" --version
$env:RETAKE_INSTALL = "source"
irm https://nodetool-ai.github.io/retake/install.ps1 | iex
```

The installer and later song builds look there automatically. This leaves your system PATH unchanged. In Visual Studio Build Tools, choose **Desktop development with C++** to install the C toolchain and Windows SDK used by the audio, MIDI and window code. Retake compiles no C++ source.

### Desktop archives

The [CI workflow](.github/workflows/ci.yml) builds and tests desktop archives on every CI run. Manual runs, nightly builds and version tags retain the downloads. It targets macOS arm64, Linux arm64 and x64, and Windows x64. Each archive contains the CLI, desktop app, bundled examples, source used for song builds and licenses.

[Desktop binary E2E](.github/workflows/binary-e2e.yml) runs on fresh machines with the packaged artifacts, test harness and installers. It verifies checksum rejection, installation, editing, reopening, rebuilding an older take, playback, mixer changes, agent marks and stereo WAV export without installing Blood. Publication requires all four platforms to pass. Use the workflow’s **Run workflow** button with an existing tag to retest the public downloads against the published checksums.

A pushed version tag such as `v0.3.0` publishes the four archives and `SHA256SUMS` to GitHub Releases after all matrix jobs succeed. A suffix such as `-rc.1` marks a prerelease. Manual and nightly artifacts expire after seven days. The packaging check unpacks each archive, creates a temporary project and renders a note from the example. No release is created on a normal push.

### Build it by hand

With Blood 0.0.29 on macOS (on Linux and Windows, use the source installer):

```sh
blood pkg fetch
blood build --release retake.cli.main -o build/retake
blood build --release retake.app.main -o build/retake-app
build/retake open songs/how-low-60s
```

On x86-64 CPUs without AVX2/BMI2 (pre-Haswell Intel or pre-Zen AMD), set `BLOOD_CPU=native` (for this machine) or `BLOOD_CPU=generic` (for portable binaries) when running `blood build` by hand; the install scripts and `retake` song builder default `BLOOD_CPU=native` when unset.

On Linux and Windows, use `Ctrl` where this page says `Cmd`. To zoom, hold `Ctrl` and turn the wheel, or pinch.

### Build the WebCLAP instruments

Run `make webclap` with Blood 0.0.29, Clang, LLVM's `wasm-ld` and Python 3.
It exports all 51 named instruments and drum kits as one collection in
`build/webclap/Retake.wclap` and as separate plugins in `build/webclap/individual/`,
plus the self-contained preset factory in `build/webclap/Retake-Presets.wclap`
and `build/webclap/presets.json`, along with `LICENSES.txt` and `Retake-source.zip`.

With Node.js and npm installed, `make webclap-export` creates `build/Retake-WebCLAP.zip`
with all formats, presets, source, licenses and the offline keyboard (`Audition.html`).
For native desktop DAWs, `make clap` builds `build/clap/Retake.clap` and
`build/clap/Retake-Presets.clap`, and `make vst3` wraps them into standalone
`build/vst3/Retake.vst3` and `build/vst3/Retake-Presets.vst3` bundles via `clap-wrapper`.
See the [WebCLAP & plugin build guide](webclap/README.md) for setup, host support and tests.

## Update Retake

**Desktop releases** install side by side. Set `RETAKE_DIR` to a new folder before running the installer again. Keep the previous folder and open existing projects by path. The installed Git revision is in `REVISION`.

**Git checkouts** support the built-in updater.

Open **Settings** and choose **Check for updates**. When an update is available, stop playback, finish any edits and choose **Install update**. Choose **Restart Retake** when you're ready to reopen the same song. If you started the window directly with `retake-app`, close and reopen it yourself.

Ask your agent to **update Retake**, or close the window and run these commands from the Retake folder. The first checks for updates. The second downloads the changes and rebuilds both programs.

```sh
build/retake update --check
build/retake update
```

In Windows PowerShell, use `.\build\retake.exe update --check` and `.\build\retake.exe update`.

Retake follows the current branch’s Git upstream and only fast-forwards. Your own song folders, takes and marks stay in place. If Git reports a conflict, save your edits separately before resolving it. If a build fails, fix the reported error and run the update again. It rebuilds even when the source is current.

If your version predates `retake update`, run `git pull --ff-only` in the Retake folder, then `sh docs/install.sh --source` on macOS or Linux, or `.\docs\install.ps1 -FromSource` in PowerShell.

## Create and reopen a song

Retake creates new songs in `projects/`, which Git ignores. The tracked examples stay in `songs/`. Existing songs open at their current paths. Back up your projects separately before replacing a downloaded installation.

```sh
build/retake new "Night Train"
```

This creates a four-bar electric piano and bass starter in `projects/night-train/`. Edit `song.json` for notes and built-in sounds. Change `instruments/band.blood` only for custom code. Retake supplies the default mix. The command leaves existing folders, the active mark and your trust settings alone.

Review the instrument code first. If you trust it, run the following from the Retake folder.

```sh
build/retake trust projects/night-train
build/retake open projects/night-train
```

Run `open` again to return to the current take in the same window. Retake renders edits to trusted songs when no mark is in progress. Opening a different song gives it a separate window.

The timeline starts with the entire song in view. **Song** beside **Sections** shows the duration. When zoomed in, the thin bar below the section names shows the visible range. Click **Fit song** to see everything while keeping your selection. **Fit** or `Z` zooms to a selection when you have one.

## Instruments

Choose **+ Track → Synths** or **+ Track → Drum machines** to open an instrument in its own window. On an existing track, click the instrument name marked **↗**. Play the keys or pads, drag a control and click **Apply** to save. The [instrument windows guide](references/instrument-panels.md) covers all 30 panels, their controls and the hardware references.

Retake also includes 17 CHIMERAX models and three Cremona bowed strings. The grand piano and four brass instruments use the [Blood port of the CHIMERAX models](physical/README.md) for both live MIDI and song rendering.

Hear 29 instruments in [the listening room](https://nodetool.ai/retake/instruments.html), or choose a solo clip below. Retake rendered every performance. The previews add a little room reverb and use matched playback levels.

Choose **+ Track** to play an instrument. The [preset guide](references/preset-guide.md) pairs kicks, backbeats, hats, bass and synths for 12 genres. Eight [WT-1 sounds](references/preset-guide.md#wt-1-by-style) have individual tracks with suggested playing ranges. Click an instrument name below to read the source, or see the [instrument guide](references/instrument-guide.md) for presets and sound IDs.

### Synths, organ, voices and drums

| Instrument | Performance | Listen |
|---|---|---|
| [MOOGX D](instruments/moogx.blood) | Three oscillators and a ladder filter on a syncopated bass line | [▶ 9s](https://nodetool.ai/retake/instruments.html#moogx) |
| [PROPHET-X 5](instruments/prophetx.blood) | Brass chords with short offbeat stabs | [▶ 9s](https://nodetool.ai/retake/instruments.html#prophetx) |
| [JUNO-X 60](instruments/junox.blood) | Warm strings with a wide stereo chorus | [▶ 9s](https://nodetool.ai/retake/instruments.html#junox) |
| [DXXX](instruments/dxxx.blood) | Six-operator FM electric piano with a bright upper melody | [▶ 10s](https://nodetool.ai/retake/instruments.html#dxxx) |
| [HammondX B-3](instruments/hammondx.blood) | Tonewheel organ chords and a blues lick through a rotary speaker | [▶ 10s](https://nodetool.ai/retake/instruments.html#hammondx) |
| [FableSynth WT-1](instruments/fablesynth.blood) | A fast, repeating pattern of glassy wavetable plucks | [▶ 9s](https://nodetool.ai/retake/instruments.html#fablesynth) |
| [CHOIRX](instruments/choirx.blood) | Four-part harmony with soft, rounded vowels | [▶ 11s](https://nodetool.ai/retake/instruments.html#choirx) |
| [STRATA](instruments/grainy.blood) | Overlapping clouds of grains from the Glass Cathedral preset | [▶ 9s](https://nodetool.ai/retake/instruments.html#grainy) |
| [DRUMX](instruments/drumx.blood) | A break with quiet hi-hat pickups, open hats and a tom fill | [▶ 10s](https://nodetool.ai/retake/instruments.html#drumx) |

### CHIMERAX · Piano

| Instrument | Performance | Listen |
|---|---|---|
| [Concert Grand Piano](physical/piano.blood) | Rolling arpeggios over low octaves | [▶ 12s](https://nodetool.ai/retake/instruments.html#grand_piano) |

### Cremona · Bowed strings

| Instrument | Performance | Listen |
|---|---|---|
| [Solo Violin](instruments/chimerax_violin.blood) | A climbing solo that settles back on the open D | [▶ 11s](https://nodetool.ai/retake/instruments.html#violin) |
| [Solo Cello](instruments/chimerax_cello.blood) | A low, lyrical phrase reaching into the upper strings | [▶ 11s](https://nodetool.ai/retake/instruments.html#cello) |
| [Double Bass](instruments/cremona_double_bass.blood) | A pulse on the low E with a chromatic turn | [▶ 9s](https://nodetool.ai/retake/instruments.html#double_bass) |

### CHIMERAX · Brass

| Instrument | Performance | Listen |
|---|---|---|
| [Solo Trumpet](physical/brass.blood) | A short fanfare spanning an octave | [▶ 8s](https://nodetool.ai/retake/instruments.html#trumpet) |
| [French Horn](physical/brass.blood) | Long, connected notes rising from the low register | [▶ 11s](https://nodetool.ai/retake/instruments.html#french_horn) |
| [Orchestral Trombone](physical/brass.blood) | A blues phrase with a chromatic pickup | [▶ 8s](https://nodetool.ai/retake/instruments.html#trombone) |
| [Orchestral Tuba](physical/brass.blood) | A bouncing bass line across two registers | [▶ 9s](https://nodetool.ai/retake/instruments.html#tuba) |

### CHIMERAX · Woodwinds and voice

| Instrument | Performance | Listen |
|---|---|---|
| [Warm Clarinet](instruments/chimerax_clarinet.blood) | A flowing line that crosses the register break | [▶ 9s](https://nodetool.ai/retake/instruments.html#clarinet) |
| [Tenor Saxophone](instruments/chimerax_tenor_sax.blood) | A syncopated melody with space between phrases | [▶ 10s](https://nodetool.ai/retake/instruments.html#tenor_sax) |
| [Concert Wood Flute](instruments/chimerax_wood_flute.blood) | A quick ascent into the high register | [▶ 9s](https://nodetool.ai/retake/instruments.html#wood_flute) |
| [Shakuhachi Bamboo](instruments/chimerax_shakuhachi.blood) | Breathy sustained notes separated by a pause | [▶ 11s](https://nodetool.ai/retake/instruments.html#shakuhachi) |
| [Terracotta Ocarina](instruments/chimerax_ocarina.blood) | A lilting melody in the upper octave | [▶ 9s](https://nodetool.ai/retake/instruments.html#ocarina) |
| [Choir Vocal Tract](instruments/chimerax_vocal_tract.blood) | Changing vowel shapes over three-part harmony | [▶ 10s](https://nodetool.ai/retake/instruments.html#vocal_tract) |

### CHIMERAX · Percussion

| Instrument | Performance | Listen |
|---|---|---|
| [Concert Marimba](instruments/chimerax_marimba.blood) | A low ostinato under quick mallet runs | [▶ 8s](https://nodetool.ai/retake/instruments.html#marimba) |
| [Glockenspiel & Bells](instruments/chimerax_glockenspiel.blood) | Bright, overlapping bell tones | [▶ 10s](https://nodetool.ai/retake/instruments.html#glockenspiel) |
| [Taiko & Timpani](instruments/chimerax_taiko.blood) | Low drum strikes answered by a quick roll | [▶ 11s](https://nodetool.ai/retake/instruments.html#taiko) |
| [Tibetan Gong](instruments/chimerax_gong.blood) | Four spaced strikes with long metallic tails | [▶ 8s](https://nodetool.ai/retake/instruments.html#gong) |
| [Bowed Tibetan Bowl](instruments/chimerax_singing_bowl.blood) | Sustained tones building into a chord | [▶ 13s](https://nodetool.ai/retake/instruments.html#singing_bowl) |
| [Handpan](instruments/chimerax_handpan.blood) | A repeating low D surrounded by ringing accents | [▶ 10s](https://nodetool.ai/retake/instruments.html#handpan) |

## Global shuffle

Drag **Shuffle** horizontally in the transport. Release to render one change, or use **−** and **+** for single percentage points. Double-click the percentage to reset. **Cmd+Z** undoes a change.

At **50%** the sixteenths are straight. **60%** delays the second sixteenth of each pair by 20% of a sixteenth, about 29 ms at 105 BPM. **67%** is close to triplets. The maximum is **75%**. The song stores the percentage in `song.json` as `"shuffle": 60`. Omitting the field gives 50%.

Shuffle moves note and audio slice starts on all tracks. It preserves manual offsets and leaves the timing inside recorded audio intact. Pattern swing adds to the global delay up to a combined half-sixteenth. To match a recording with a variable groove, cut the hits individually and use their shifts for the remaining timing differences.

## Change a track’s sound

BL-303 is the FableSynth bass instrument with 22 presets. Its saved IDs still begin with `rt_bl1_` for compatibility. TB-303 is a separate instrument with seven presets.

Click a track name to open the channel below the timeline. Choose **Instrument** to browse instrument families, then select a preset. **Preset** opens the current family directly. In the mixer, use the arrow beside the sound under the track name.

During playback, Retake previews supported built-in presets on the track while **Saving…** is visible. With playback stopped, selecting a built-in preset plays a short note. On a single-sound track you can pick another preset while the first one saves. The track keeps its name and the preset appears in the channel. Use **Cmd+Z** on Mac or **Ctrl+Z** elsewhere to undo each change.

On a track with several sounds, **Next sound** cycles through the voices you can replace. The top line shows which voice will change. Wait for the save to finish before changing another voice on that track. Audio clips and buses have no instrument selector.

If the song opens for playback only, the picker keeps your choice. **Show folder** lets you review the instrument code. Choose **Trust folder and apply** only if you trust that code. Retake will remember your approval and retry the switch. **Cancel** leaves the sound and trust settings unchanged.

## Metronome

Click **Click** beside **Loop** or press **C** to toggle the metronome. The first beat of each bar has a higher, louder tick. Playback starts with the click off each time you open the app. During MIDI recording the same button controls the separate Recording click preference. The click stays out of exports.

## Loop playback

Drag across the numbered bar ruler to set a loop. The orange band snaps to the visible grid. Drag either edge to resize it, or drag the middle to move it. Hold Shift to draw a new range over an existing loop. Hold Command while starting a drag to bypass snapping. Escape cancels a drag.

Click **Loop** or press **L** to toggle playback looping. A selection or open mark takes priority over the last ruler range. With no range, Retake loops the current section. Press **Space** to play or pause.

## Mark a moment

- Hold `M` while something bothers you. The mark starts 1.5 s before the press.
- Or drag to select a part, or click a note. Then tap `M` or click the Mark button. A drag alone makes no mark.
- Press `Esc` to discard the open mark. Press `Esc` again to clear the selection.

## Browse and restore takes

You can play the current take while Retake calculates its waveform and loudness. Comparisons wait for both loudness readings so switching takes keeps the levels matched.

Open **Takes** in the sidebar. Choose any saved take to preview it at the current playhead. The sidebar player shows that take’s waveform. The main timeline stays on the current arrangement. Press **B** to compare, or choose **Back to take…** to leave the preview. Return to the current take before recording MIDI. If audio is missing or incomplete, choose **Rebuild…** to render it from the saved code for a trusted song.

- **Revert song…** makes the selected take current, including its instrument code. Retake saves any unsaved song files as a take first. The mixer stays as it is. Reverting to a pending **Try three** option also confirms that choice on its mark.
- **Restore track…** lets you choose one track from the preview, including a deleted track. Confirm to create a new take with its notes, clips, sound choices and controller automation. Recovered tracks go at the end so existing sidechain inputs stay in place. If a newer track reused a deleted track’s ID, Retake keeps both. The current tempo, sections, mixer, shared instrument code and other tracks stay in place. If only the instrument code changed, use **Revert song…** to bring it back.
- Both choices leave the original takes available. To return to an earlier arrangement, select that take and choose **Revert song…**. Mixer undo stays available after a restore.

## Compare and direct takes

Click **Hear passage** to audition a draft or pending request. Use **Replay** on a kept or undone mark to compare its original and changed takes, even after later edits. The upper waveform follows the marked tracks and the smaller waveform shows the mix. The orange line spans the mark. The ruler uses the original tempo. **Show tracks** shrinks the comparison back into the card.

- Press `Space` to play both or stop. Click a row to hear one version. Switch in time with `B` or click another row. Use `L` to loop, `V` to isolate the marked tracks and `Esc` to return to the song.
- **Note events** lists sound names, positions and source lines. The identical track count compares the original dry audio in the displayed passage.
- Long passages have **Previous** and **Next** controls for beat-aligned parts up to 16 seconds. Preview uses a copy of the current mixer with mute and solo cleared, then matches levels by attenuation. It leaves the song, mixer and loop intact.
- If an older render is missing, **Rebuild audio** runs the saved take’s instrument code for a trusted song. This also works from the terminal with `build/retake rebuild SONG TAKE`. The original snapshot and its audio assets must still exist.

### Try three

Write a mark and choose **Try three** in the field or on a saved draft. Your coding agent makes three checked variations from the same original. **Compare** plays all four in order. **Use 1**, **Use 2** or **Use 3** applies a choice. **Keep original** dismisses them. If you have edited the song in the meantime, Retake protects the newer edits.

### More like this and musical memory

Select a passage and click **Love**. In **Rules → More like this**, drag that reference onto another track or the waveform. You can also select a target passage first and click the reference. Review the draft, describe what you want to carry over and send it. The reference stays attached to the draft even if you remove it from the list.

Use **Remember** on a kept mark to save a named before-and-after example. Subsequent marks send those preferences to your coding agent. Undoing the change pauses the example. **Rules → Musical memory → Forget** removes it. References and examples stay in the song’s `.retake/memory.json`.

### Read the notes of a clip

Double-click a clip to open its piano roll. You can also select a clip and press **P** or click **Notes** beside Mark. Pitched notes stand on a keyboard. Drums stand on one row per sound. Softer notes are paler, and a vertical line shows where the pattern repeats. Point at a note to read its pitch, position, length and level.

Drag a note sideways to move it, up or down to change pitch (level for drums), or drag its right edge to shorten or extend it. A chord moves together, and edits apply wherever the pattern repeats. Press **Cmd+Z** to undo.

Click a note or drag across empty space to select a passage. **Shift**-drag starts a selection over notes. Drag a selected note to move the group. Tap **M** or click **Mark** to give feedback in the roll. **Enter** sends it and **Esc** discards the draft.

Click the ruler to move the playhead. Scroll to move through the rows, pinch or press **G** and **H** to zoom, and press **Z** to fit the clip. **Space** plays the song and **L** loops the selection. **Esc** or **P** returns to the timeline.

### Draw pattern automation

Select a clip by its name. Press **A** or click **Automation** beside Bars. Choose Volume, Expression, Pan, Cutoff or Resonance. Drag across the graph, or select a point with Left and Right and adjust it with Up and Down. Pan is centered at 50%. **Space** plays the saved take. Use **Reset** to clear a curve and **Cmd+Z** or **Ctrl+Z** to undo a stroke.

**Apply to pattern** saves one controller on every repeat of that pattern. The app renders a take for playback and export. Undo from the arrangement restores the previous curve. The drawing grid has four steps per beat, up to 256 intervals per pattern. The editor displays normalized percentages.

If saving fails, the curve stays open for retry. If a new take keeps the same pattern and controller, you can keep drawing through the change. If the curve no longer matches, Retake keeps the draft in memory until you close the app. Select the matching clip and press **A** to recover it. The draft reopens only when the pattern name, track, length and original controller still match. Review the curve before applying it.

### Draw energy

Choose **Draw energy** beside Marks. Drag across the bars to show where the arrangement should feel sparse or full. Each bar starts at 50%. Left and Right select a bar, Up and Down adjust its intensity, and `Cmd+Z` or `Ctrl+Z` undoes a stroke. `Space` plays the current take. **Send · Whole song** gives your coding agent the curve as a whole-song mark to interpret through instrumentation, density and dynamics. **Cancel** or `Esc` discards it.

Replay works locally. New musical edits use your existing agent running `build/retake next --song SONG`.

## Place tracks on Stage

Select **Stage** next to **Mixer**, then choose **Studio**, **Hall** or **Sanctuary**. All tracks share that room. **Off** bypasses Stage and keeps your positions. Songs start with Stage off.

Drag a track left or right to place it across the stereo field. Move it toward the back to soften the direct sound and bring out the reflections. The stereo microphones are at the bottom. For overlapping tracks, select a name on the right and click an empty spot. Grouped tracks move together on their bus.

**Reset positions** restores the starting layout. Use **Cmd+Z** to undo a move, reset or room change. Retake saves the layout in the song’s mixer and uses it for both live playback and WAV export. Existing **Space** and **Echo** sends still work independently.

## Mix with effects

Choose **Tracks** or **Mixer** at the right end of the transport, press `F3`, or choose **View → Mixer** on macOS. Both views share the selected track. Click a name in the mixer to select its track. Double-click a track name in either view to show that track in the other view. Page through tracks with **‹** and **›**. The master stays on the right. Hold Shift for fine changes to a fader or knob. Double-click to return to the song default and release the hold.

Each track and the master have eight insert slots. You can use up to four of each plugin.

- Click an empty slot to add a plugin, or drag one from the header. It starts on and held. Click power to bypass it or **×** to remove it. Removal holds power off, so an agent can only suggest switching it back on.
- Click a plugin name to open its window. Click again to bring it forward. Several windows can stay open. Space plays or pauses the song. Esc closes the focused plugin window.
- Drag a name to change the order or move it to another strip. The line shows where it will go. Its settings and window follow it. Hold Option while dropping to copy it. Esc or dropping outside the strips cancels.
- The **⋯** menu also lets you move, copy or insert before a slot. Use **Move up** and **Move down** to set the order. One `Cmd+Z` undoes a whole add, move, copy or removal.
- For example, add **COMP** twice on Bass. Set the second compressor’s sidechain to Kick. Drag **COMP 2** to Master. The first compressor stays on Bass and the moved one keeps Kick as its key.

The master fader controls the sum of the tracks and the effects returns. Its inserts run next, in the order shown. The safety **Limiter** always runs last. Click **Limiter** on the master to set the ceiling. The master displays loudness, output peak and limiter gain reduction. Playback and WAV export use the same settings.

Older songs keep the order **EQ → OTT → COMP → FINISH**. The mixer shows inserts that are enabled, held, suggested or changed. The first manual edit saves the strip’s order. A plugin shown as **Unavailable** stays in the file and passes audio through.

### Plugin windows

Drag knobs vertically, use the arrow keys or click a value to type it. The graphs preview the settings even while bypassed. During playback, cyan shows signal level. The dynamics plots show response before automatic makeup. The trace along the top shows the last three seconds of gain reduction, newest on the right.

- **EQ** has four bands with gain, frequency, Q and a choice of low shelf, bell or high shelf. Drag a point horizontally for frequency and vertically for gain. One undo restores both. Select a band by number to edit overlapping points. Zero gain bypasses a band. The live stereo spectrum covers −84 to 0 dBFS independently of the gain scale.
- **OTT** splits at 120 Hz and 2.5 kHz. Depth blends in compression, Time scales attack and release, and Up and Down control how strongly it lifts quiet sounds and restrains loud ones. Each meter shows a band’s boost or cut before makeup.
- **COMP** uses stereo-linked detection and automatic makeup with **Sidechain** set to **Self**. Each instance has its own key. Type a track name or number, starting at 1. The source follows track order and is tapped before effects, mute and fader. External keys disable makeup. Key HP filters only the detector.
- **Reverb** on the master controls the shared send. Raise **Space** on a track to send it to the return. Plate blends the original room into a stereo plate. At 0% you hear the original room. Decay sets the tail length in seconds. Damp darkens it. The meters show send and return levels.

### FINISH

Use **FINISH** anywhere on a track or the master. Its meters show input, clipper reduction and output.

- **Low cut** removes rumble from both channels. **Tilt** brightens the mix at positive values and warms it at negative values.
- **Mono bass** filters low frequencies out of the stereo difference signal. **Width** adjusts that signal across the remaining spectrum. Use 100% for the original width or 0% to check the mono mix.
- **Push** adds gain before **Soft clip**. At 0% the clipper is bypassed. Increasing it rounds peaks progressively earlier, reaching a knee near −6 dBFS at 100%. Both channels share the same gain reduction.
- **Trim** adjusts the level after clipping. Match loudness with the bypassed mix before comparing.

The dynamics, four-band EQ and plate algorithms are adapted from FableSynth's `src/engine/ott-worklet.js` (MIT). Retake uses its own control smoothing and shared reverb send.

## Set the scope of a mark

The card of a mark shows how your agent understood it, and the scope of the change. Click the scope to choose "Only here", "This sound everywhere" or "The whole song".

- While the agent works, it must confirm your choice.
- After the change is live, a wider scope sends the mark back to your agent.
- A narrower scope first takes the change back. This is possible only for the newest change.

## See your marks

A song can have up to 32 tracks, and each has its own hue. Muted tracks and tracks excluded by solo dim. When the rows no longer fit, scroll vertically or use the arrows beside the visible track range near Mix. The channel strip stays below the tracks.

- A mark stays on its object as an orange box: on the notes, on the curve of a parameter, or on the clip. Its badge shows the state: number (waits), `...` (the agent works on it), `?`, `!` or a check mark (done).
- The box moves with light while the agent works on it. Completed marks fade until you hover, focus or open them.
- Point at a box to find its card. Point at a card to find its box. Click a badge to open the card.

## Move, trim and edit clips

- Drag a clip’s name bar up or down to move it to another track. Drag sideways to change its start by whole bars. Instrument clips use the destination track’s sounds. Audio clips move between audio tracks. The preview shows which parts of existing clips the drop will replace. Hold `Option` (or `Alt`) while dragging to copy the clip instead of moving it.
- Drag the left or right edge of a clip to trim it. The pointer is a left-right arrow.
- If you make a clip longer than its pattern, the pattern repeats.
- A clip that you put on another clip cuts the part below it. `Cmd+Z` gives it back.
- Click a name bar to select the clip. If a selected range holds several clips, they move together. `Cmd+A` selects all clips across the song.
- Press `Delete` or `Backspace` to delete the selected clips.
- Press `Cmd+C` to copy, `Cmd+X` to cut, and `Cmd+V` to paste at the playhead's bar.
- Press `Cmd+D` to duplicate the selected clips immediately after their span.
- Press `Cmd+T` to split the selected clips at the bar line nearest the playhead.
- Below the name bar, drag to select. The pointer is a cross. Hold `Shift` to select from any place.

A track that is less than 44 points high has no name bar. You can trim its clips, but you cannot move them.

## Export a WAV

On macOS, choose **File → Export Song…** (`Shift+Cmd+E`). On Windows and Linux, click **Export…** in the top bar. Choose a destination folder or cancel to leave everything untouched. Linux uses Zenity or KDialog for the folder picker.

WAV exports keep at least one second after the rendered tracks. Echo and Space sends can extend that tail up to 30 seconds. Retake trims quiet endings 100 ms after the last sample above −96 dBFS and fades the final 10 ms if the tail reaches the render limit.

Retake exports in the background using the mixer settings from when you confirmed the export. It writes the current take directly into that folder as a 48 kHz, 32-bit float stereo WAV. The filename includes the song folder and take number, for example `night-train-take-2.wav`. If that file exists, Retake keeps it and writes `night-train-take-2 (2).wav`.

## Menus

On macOS, the menu bar has these commands. On Linux and Windows, they are buttons in the top bar.

- **Retake → Settings** (`Cmd+,`)
- [**File → Export Song…**](#export-a-wav) (`Shift+Cmd+E`)
- **Take:** hear an older take, go back, or make the older take current. A check mark shows the take that plays.
- **View → Side Panel** (`Shift+Cmd+P`) opens or closes the side panel. In a wide window, **Panel** in the transport does the same. The panel opens by itself when the song has marks

## Add and delete tracks

- Click **+ Track** in the track header column next to **Mix** (or press `Cmd+Shift+N`) to add a new track with any [built-in instrument](#instruments) or any instrument from the current song. The new track arms automatically for MIDI playing and recording.
- Click **Delete…** beside **+ Track** to see the tracks and their clip counts. Click **Delete** next to the track you want to remove. **Cancel** or `Esc` closes the list without changes. `Cmd+Z` restores the track, patterns and clips.
- You can also use **Delete track** in the open channel strip or `Cmd+Backspace` on an open or armed track. With no active track, the shortcut opens the list.

## Audio tracks

On macOS, choose **+ Track → Audio Track…** and select a mono or stereo file such as a WAV, MP3, AIFF or M4A. Set the source start and end in seconds, pitch in whole semitones, and the first bar. The default bar follows the playhead. Click **+** beside the track name to add another clip in empty bars.

Select the clip header and click **Edit Clip…** in the bottom strip to change the source range or pitch. Repeats share those settings. Import the file again for an independent cut. Retake reuses the project WAV when the decoded file and name match. Drag the clip header to move it and extend the right edge to loop the pattern. Undo works with **Cmd+Z**.

Set **Stretch to (beats)** to fit the selected audio to the song tempo. In 4/4, enter **4** for one bar or **8** for two bars. Fractional beats work too. Pitch then changes independently of duration, so you can transpose a loop without losing its timing. For a stretched clip, resizing the note changes the target length. Very large changes can soften attacks or introduce audible repetition.

Leave the value at **0** for tape speed. At +12 semitones a one-second region then plays in half a second. New clips occupy whole bars, with silence after the source ends. The song end limits new clips, and the pattern end limits edits.

Retake stores decoded WAVs in the song’s `audio/` folder. Keep it with `song.json` when moving the project. Removing a clip leaves its file available to older takes. The renderer on all platforms also accepts WAV references in `samples/`. An `rt_audio` lane uses notes like this one, with C4 at original pitch. With `stretch` enabled, `len` specifies the target in sixteenths. Otherwise it caps playback.

```json
{"at":"1.1.1","len":4,"pitch":"C5","audio":{"file":"audio/voice.wav","start":0.25,"end":1.25,"stretch":true}}
```

## MIDI Learn

- Click **MIDI** in the lower bar or the **Mixer** header (or press `Cmd+Shift+M` / **View → MIDI Learn**) to enter MIDI Learn mode.
- Click a slider, fader, plugin knob, power switch, Mute or Solo key, then move a knob or fader on your MIDI controller to bind it immediately. Each plugin instance has its own mapping. Press `Backspace` while a control is selected to unmap it, or `Esc` in the main window to exit.
- Click **Mappings** (or **View → MIDI Mappings…**) to view live incoming CC values, switch a track mapping between **Track** (pinned to one track) and **Active** (follows whichever track is open or armed), invert a control, or clear bindings. Mappings are saved automatically in `~/.config/retake/settings.json`.

## Record MIDI and controllers

- Open **Settings** with `Cmd+,` (on macOS also in the Retake menu, on Linux and Windows in the top bar) to choose your **Audio output** device and buffer size (`64`, `128`, `256`, `512` frames), select a **MIDI input** port (or All devices), filter by **MIDI channel**, and toggle **Live MIDI monitor** and **Recording click**. Settings persist in `~/.config/retake/settings.json`.
- Connect any USB or virtual MIDI keyboard or controller (CoreMIDI on macOS, WinMM on Windows). Retake connects automatically and monitors notes and controllers live when a lane is armed.
- Click `R` on a track header to arm that lane for MIDI recording, then press `R` (or the Record button in the transport) to start recording along with playback and a click track.
- Press `R` or `Space` to stop and commit the recording as a new pattern and clip in `song.json`, or press `Esc` to discard it. `Cmd+Z` takes back the entire recording in one step.
- Recorded notes preserve velocity, micro-timing, chords, and sustain pedal (`CC 64`).
- Recorded controllers — Mod Wheel (`CC 1`), Volume (`CC 7`), Pan (`CC 10`), Expression (`CC 11`), Sustain (`CC 64`), Resonance (`CC 71`), Filter Cutoff (`CC 74`), any other `CC 0–127`, Pitch Bend, and Aftertouch — are simplified into clean breakpoints on the pattern in `song.json`, shape the rendered sound, and appear as automation curves when you open the lane.
- Recording only controllers (without playing notes) over an existing clip preserves the notes in that span so you can overdub filter sweeps, expression, or mod wheel passes.

## Change a note

- Drag a note to the left or right to move it in time. It moves on the grid. Hold `Cmd` to move it without the grid.
- Drag a note up or down to change its pitch. For a drum, this changes its level.
- Drag the right edge of a note to change its length.
- To move several notes, drag over them to select them. Start on an empty place or hold `Shift`. Then drag one of the selected notes. All of them move, and `Cmd+Z` takes the move back in one step.
- Press `Delete` or `Backspace` to remove the selected note.
- Press `Esc` during a drag to cancel it.
- Hold `Shift` and drag to select a range over notes.
- A small note does not move alone. Zoom in first, or select a range with the note in it.

A change applies to the pattern. A note stays inside its pattern, so a group stops when one of its notes is at the edge. All repeats of the pattern change together. The app makes a take and reuses unchanged tracks when their cached audio and instrument code still match.

A note that you changed is locked. It has a small orange dot. The agent cannot change it. To remove the lock, select the note and click `Unlock`.

Press `Cmd+Z` to take back the newest change.

## Folders

| Folder | Contents |
|---|---|
| `app/` | The window |
| `mixer/` | The permanent controls and live effects |
| `engine/` | Oscillators, filters, voices, rendering |
| `checks/` | Measurements |
| `song/` | File formats of a song folder |
| `cli/` | The `retake` command |
| `songs/how-low-60s/` | The example song, 35 bars |
| `references/` | Guides for the agent |
| `tests/` | End-to-end tests (`python3 tests/e2e.py`), a test of the real start (`python3 tests/smoke.py OUT`), and the short song that they use |

## Trust

A song folder contains code that runs on your computer. Retake builds only the example song and folders you explicitly trust in [the sound picker](#change-a-tracks-sound) or with `build/retake trust SONG`. An untrusted song with a finished render opens for playback only.

## Limits

- Takes are measured, not heard.
- Songs with imported audio, custom sample loaders or concert instruments still render every track after a note edit.
- There is no rules measurement yet.

## License

Retake’s original code (including the Blood ports of FableSynth and CHIMERAX) uses the [MIT license](LICENSE). The Blood port of [Cremona](https://github.com/georgi/violin/tree/4d498b1) in `instruments/cremona.blood`, `cremona_body.blood`, `cremona_plate.blood` and `cremona_string.blood` uses [AGPL-3.0](licenses/Cremona-AGPL-3.0.txt). The default build includes this port. Miniaudio (`app/vendor/miniaudio-LICENSE.txt`) and the page fonts (`docs/fonts/OFL.txt`) also have their own licenses.
