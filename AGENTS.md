# Retake

## UI tests

Always run UI tests offscreen. This includes screenshots, smoke tests, playback probes, instrument and effect windows, pickers and browser checks.

- Use `ui.FakeShell` for interaction tests, `ui.SurfaceMode.Headless` for rendering and a headless browser for web checks.
- Build the current app before testing. The screenshot and playback probes use headless surfaces. For other test launches, set `RETAKE_BACKGROUND=1` to keep the studio and its editors offscreen.
- If a test requires the native window system, run it on a separate virtual display or an isolated desktop. A window behind other apps, minimized or unable to take focus still uses the user's desktop.
- Run picker tests through `python3 tests/native.py`. Real dialogs require Xvfb or an isolated hosted runner.
- Never show a test window on the user's desktop, change focus or move the user's pointer. If no offscreen backend is available, report which check could not run.
- Use a temporary song and preferences for tests that write files. Set `RETAKE_AUDIO=null` and `RETAKE_MIDI=null` for silent audio and virtual MIDI.
