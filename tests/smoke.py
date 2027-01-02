#!/usr/bin/env python3
"""Starts the real programs on this computer: the first start of the example, pictures of the
window, and playback in real time.

    python3 tests/smoke.py OUT_FOLDER [--no-play | --play] [--buffer-frames N] [--pulse]

All studio and editor surfaces render offscreen. Audio output is silent and MIDI input is simulated.
Add --pulse to also record the output of a private PulseAudio server.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

import audio_checks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE = ".exe" if os.name == "nt" else ""
RETAKE = os.path.join(ROOT, "build", "retake" + EXE)
APP = os.path.join(ROOT, "build", "retake-app" + EXE)
SONG = os.path.join(ROOT, "songs", "how-low-60s")


def check(cond, what):
    if not cond:
        sys.exit("FAIL " + what)
    print("ok   " + what, flush=True)


def run(command, env, seconds):
    """Runs a program to its end. The output goes to a file: a helper process that lives longer
    than the program would keep a pipe open. A program that hangs still shows what it printed."""
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as log:
        p = subprocess.Popen(command, env=env, stdout=log, stderr=log)
        try:
            p.wait(seconds)
        except subprocess.TimeoutExpired as exc:
            log.seek(0)
            sys.exit(f"FAIL {exc}\n" + log.read()[-4000:])
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
        log.seek(0)
        return p.returncode, log.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--play", action="store_true", help="skip the offscreen pictures")
    mode.add_argument("--no-play", action="store_true", help="only check startup and pictures")
    parser.add_argument("--buffer-frames", type=int, choices=(64, 128, 256, 512),
                        help="buffer size for the playback probe, defaults to the app setting")
    parser.add_argument("--pulse", action="store_true", help="also check a private PulseAudio sink")
    args = parser.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    # The probes move faders, save settings and submit a mark. Never run
    # those operations on a musician's working files or preferences.
    with tempfile.TemporaryDirectory(prefix="retake-window-") as work:
        song = os.path.realpath(os.path.join(work, "how-low-60s"))
        shutil.copytree(SONG, song, ignore=shutil.ignore_patterns(
            "takes", "marks", "cache", ".retake", "export", "*.wav", "proposals.json"))
        home = Path(work, "home")
        home.mkdir()
        (home / "trusted").write_bytes((song + "\n").encode())
        env = dict(os.environ, RETAKE_BACKGROUND="1", RETAKE_AUDIO="null",
                   RETAKE_MIDI="null", RETAKE_HOME=str(home))
        code, text = run([APP, "--probe-instruments"], env, 60)
        check(code == 0 and "Instrument windows passed" in text,
              "two offscreen instruments open, reuse, audition and close independently")
        first_start(song, env)
        if not args.play:
            instrument_pictures(Path(out, "instruments"), env)
            pictures(out, song, env)
            if args.no_play:
                automation(Path(song), env)
        if not args.no_play:
            if args.buffer_frames:
                (home / "settings.json").write_text(json.dumps({"buffer_frames": args.buffer_frames}),
                                                   encoding="utf-8")
            play(out, song, env)
            if args.pulse:
                pulse(out, song, env)
            interact(out, song, env)


def first_start(song, env, cli=RETAKE, take=1):
    # The first start builds and renders the song, then opens the window.
    start = time.time()
    rendered = os.path.join(song, "cache", f"{take:03d}", "render.json")
    first = subprocess.Popen([cli, "open", song], env=env)
    try:
        while first.poll() is None and not os.path.exists(rendered) and time.time() - start < 240:
            time.sleep(0.2)
        check(os.path.exists(rendered), f"the first start rendered the song in {time.time() - start:.0f} s")
        time.sleep(8)
        check(first.poll() is None, "the window stays open")
        home = Path(env["RETAKE_HOME"])
        check(any((home / "headless-windows").glob("*.lock")) and not (home / "windows").exists(),
              "startup uses a separate offscreen window registry")
        code, text = run([cli, "open", song], env, 30)
        check(code == 0 and "existing window" in text and first.poll() is None,
              "reopening the same song hands it to the existing window")
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(first.pid)], capture_output=True)
        else:
            subprocess.run(["pkill", "-P", str(first.pid)])
            first.kill()
        first.wait()



def automation(song, env):
    """Apply one curve through the native hand-edit format on the disposable example."""
    code, text = run([RETAKE, "parameters"], env, 30)
    check(code == 0, "CLI returned the parameter list")
    catalog = json.loads(text)
    targets = {row["name"]: row["cc"] for row in catalog["pattern_controllers"]}
    check(targets.get("expression") == 11 and {row["scope"] for row in catalog["static_mixer"]}
          == {"lane", "master"}, "agent can distinguish pattern automation from mixer values")
    controls = {(c["scope"], c["key"]): c for c in catalog["static_mixer"]}
    echo = controls["master", "echo"]
    check([c["value"] for c in echo["choices"]] == [1/32, 1/16, 1/8, 3/16, 1/4, 3/8, 1/2]
          and "step" not in echo and "fine_step" not in echo
          and controls["lane", "key_lane"]["choices"][0]["label"] == "Self"
          and controls["master", "eq1_shape"]["choices"][1]["label"] == "Bell",
          "discrete controls publish labeled choices instead of numeric increments")
    original = (song / "song.json").read_bytes()
    model = json.loads(original)
    pattern = next(p for p in model["patterns"] if p["notes"] and not p.get("controllers")
                   and any(a["pattern"] == p["name"] for a in model["arrangement"]))
    curve = dict(name="expression", cc=targets["expression"], points=[dict(beat=0, value=0.5)])
    edit = dict(pattern=pattern["name"], lane=pattern["lane"], cc=curve["cc"],
                beats=pattern["bars"] * model["beats_per_bar"], before=None, after=curve)
    path = song.parent / "curve.json"

    def apply(conflict=False):
        path.write_text(json.dumps(dict(ops=[dict(Automation=dict(edit=edit))], keep=[1])),
                        encoding="utf-8")
        code, text = run([RETAKE, "hand", str(song), str(path)], env, 120)
        if conflict:
            check(code != 0 and "Automation changed" in text, "rejected simultaneous agent edit")
        else:
            check(code == 0, "applied automation edit " + text[-200:].strip())

    def stems(take):
        return {f.name: hashlib.sha256(f.read_bytes()).digest()
                for f in (song / "cache" / take).glob("*.f32")}

    before = stems("001")
    apply()
    after = stems("002")
    check(before.keys() == after.keys() and {k for k in before if before[k] != after[k]}
          == {pattern["lane"] + ".f32"}, "only the automated stem changed")
    # Remove the first of two controllers, then restore its original slot and source.
    volume = dict(name="volume", cc=targets["volume"], points=[dict(beat=0, value=0.8)])
    edit.update(cc=volume["cc"], before=None, after=volume)
    apply()
    pair = (song / "song.json").read_bytes()
    current = (song / "takes/current").read_text().strip()
    name = pattern["name"]
    source = pair.decode("utf-8")
    decoder = json.JSONDecoder()
    for i, char in enumerate(source):
        if char != "{":
            continue
        try:
            obj, end = decoder.raw_decode(source, i)
        except ValueError:
            continue
        if obj.get("name") == name and obj.get("lane") == pattern["lane"]:
            snapshot = source[i:end]
            break
    else:
        sys.exit("FAIL missing automation pattern")
    edit.update(cc=curve["cc"], before=curve, after=None)
    apply()
    edit.update(before=None, after=curve, restore=snapshot)
    apply()
    check((song / "song.json").read_bytes() == pair and
          (song / "takes/current").read_text().strip() == current,
          "clearing and undoing the first curve restored the exact two-controller take")
    del edit["restore"]
    edit.update(cc=volume["cc"], before=volume, after=None)
    apply()
    edit.update(cc=curve["cc"], before=curve, after=None)
    apply()
    check((song / "song.json").read_bytes() == original and
          (song / "takes/current").read_text().strip() == "1" and stems("001") == before,
          "undo restored the exact song and original audio")

    history = set((song / "takes").iterdir())
    pattern["controllers"] = [dict(curve, points=[dict(beat=0, value=0.7)])]
    working = json.dumps(model).encode()
    (song / "song.json").write_bytes(working)
    edit.update(before=None, after=dict(curve, points=[dict(beat=0, value=0.4)]))
    apply(conflict=True)
    check(not (song / "cache/hand").exists() and set((song / "takes").iterdir()) == history and
          (song / "takes/current").read_text().strip() == "1" and
          (song / "song.json").read_bytes() == working,
          "a conflict left agent work, history and current take intact")


def instrument_pictures(folder, env):
    folder.mkdir(exist_ok=True)
    code, text = run([APP, "--instrument-shots", str(folder)], env, 180)
    rows = [s for s in text.splitlines() if s.startswith("true ") and s.endswith(" triangles")]
    if code != 0:
        sys.exit(f"FAIL instrument screenshots exited with {code}\n{text[-2000:]}")
    # Both the synthesis and orchestra panels joined the original 30 families.
    names = {Path(row[5:].rsplit(" ", 3)[0]).stem for row in rows}
    check(len(rows) == len(names) == 32 and {"rt_bs_pd_glass_keys", "rt_bs_section_strings"} <= names,
          f"rendered all 32 instrument families offscreen (got {len(names)} distinct panels)")
    hashes = set()
    for row in rows:
        path, _, count, _ = row[5:].rsplit(" ", 3)
        data = Path(path).read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 20000 or int(count) > 4096:
            sys.exit("FAIL instrument render " + row)
        hashes.add(hashlib.sha256(data).digest())
    check(len(hashes) == len(rows), "instrument pictures are distinct and fit the Windows triangle limit")


def pictures(out, song, env):
    shots = os.path.join(out, "shots")
    os.makedirs(shots, exist_ok=True)
    code, text = run([APP, song, "--size", "1440x900", "--shot", shots], env, 240)
    print(text[-2000:])
    check(code == 0 and "shot false" not in text, "every picture was made")
    if os.name == "nt":
        # The UI library loses every triangle over this number.
        most = max(int(x.split()[1]) for x in text.splitlines() if x.startswith("triangles "))
        check(most <= 4096, f"no picture needs more than 4096 triangles ({most})")
    for name in ("add-synths", "add-drums", "delete-track", "takes-sidebar", "memory-dark", "memory-light", "energy", "automation",
                 "default", "zoom", "zoom-lane", "zoom-code", "zoom-range", "zoom-range-field",
                 "light", "lane", "takes", "scope-dark", "scope-menu-dark", "marks-dark",
                 "drag-pitch-dark", "clip-move-dark", "locked-selected-dark",
                 "mixer", "mixer-light", "mixer-small", "mixer-drag", "mixer-menu", "plugin-eq", "plugin-ott",
                 "plugin-comp", "plugin-finish", "plugin-limiter", "plugin-reverb"):
        image = Path(shots, name + ".png")
        check("shot true " + str(image).replace(os.sep, "/") in text.replace(chr(92), "/")
              and image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), "rendered " + name)
    for a, b in [("default", "add-synths"), ("add-synths", "add-drums"),
                 ("default", "delete-track"), ("default", "takes-sidebar"),
                 ("default", "energy"), ("memory-dark", "memory-light"),
                 ("mixer", "mixer-light"), ("mixer", "mixer-small"),
                 ("mixer-small", "mixer-drag"), ("mixer-small", "mixer-menu"), ("default", "light"), ("default", "zoom"), ("zoom", "zoom-lane"),
                 ("zoom-range", "zoom-range-field"), ("scope-dark", "scope-menu-dark")]:
        check(Path(shots, a + ".png").read_bytes() != Path(shots, b + ".png").read_bytes(),
              f"{a} and {b} show different UI states")
    size = os.path.getsize(os.path.join(shots, "default.png"))
    check(size > 60000, f"the picture has content ({size} bytes)")


def play(out, song, env, app=APP):
    capture = os.path.join(env["RETAKE_HOME"], "device.f32")
    shot = os.path.join(out, "playing.png")
    command = [app, song, "--probe", "6", "--trace", "--probe-capture", capture, "--probe-shot", shot]
    code, text = run(command, env, 90)
    print(text)
    Path(out, "playback.log").write_text(text, encoding="utf-8")
    check(code == 0 and "no sound device" not in text, "the audio probe completed with a device")
    check("shot true " in text and os.path.getsize(shot) > 60000, "captured playback offscreen")
    audio_checks.playback(text, capture)
    print("ok   stereo callback audio, uninterrupted transport and zero underruns")


def pulse(out, song, env):
    """Follow audio through the normal Linux backend to an isolated sink monitor."""
    home = Path(env["RETAKE_HOME"])
    runtime = home / "pulse"
    runtime.mkdir(mode=0o700)
    env = dict(env, PULSE_RUNTIME_PATH=str(runtime), PULSE_STATE_PATH=str(runtime),
               PULSE_SERVER="unix:" + str(runtime / "native"), PULSE_SINK="retake")
    del env["RETAKE_AUDIO"]
    # Use the largest user-selectable period for the shared virtual machine.
    (home / "settings.json").write_text('{"buffer_frames":512}', encoding="utf-8")
    monitor, callback = home / "monitor.f32", home / "pulse.f32"
    server = ["pulseaudio", "-n", "--daemonize=no", "--use-pid-file=no", "--exit-idle-time=-1",
              "--load=module-native-protocol-unix",
              "--load=module-null-sink sink_name=retake format=float32le rate=48000 channels=2"]
    with subprocess.Popen(server, env=env) as daemon:
        try:
            for _ in range(100):
                if daemon.poll() is not None:
                    sys.exit("FAIL private PulseAudio server exited")
                if (runtime / "native").exists() and subprocess.run(
                        ["pactl", "get-sink-mute", "retake"], env=env, capture_output=True, timeout=5).returncode == 0:
                    break
                time.sleep(0.1)
            else:
                sys.exit("FAIL private PulseAudio sink did not start")
            record = ["parec", "--device=retake.monitor", "--format=float32le",
                      "--rate=48000", "--channels=2", "--latency-msec=10"]
            with monitor.open("wb") as samples, subprocess.Popen(record, env=env, stdout=samples) as recorder:
                try:
                    code, text = run([APP, song, "--probe", "6", "--trace", "--probe-capture", callback], env, 90)
                    check(recorder.poll() is None, "the PulseAudio monitor stayed connected")
                finally:
                    recorder.terminate()
        finally:
            daemon.terminate()
    print(text)
    Path(out, "pulse.log").write_text(text, encoding="utf-8")
    check(code == 0, "system audio playback completed")
    audio_checks.playback(text, callback)
    received = monitor.read_bytes()
    audio_checks.stereo(received, "PulseAudio monitor")
    # This private sink and its monitor are both float stereo at 48 kHz.
    # Prove the device got this mix, in order, even with variable startup latency.
    sent = callback.read_bytes()
    cursor = 0
    for second in range(4, 0, -1):
        start = len(sent) - second * audio_checks.RATE * 8
        block = sent[start:start + 256 * 8]
        found = received.find(block, cursor)
        if not any(block) or found < 0:
            sys.exit(f"FAIL PulseAudio monitor missing callback audio at frame {start // 8}")
        cursor = found + len(block)
    print("ok   stereo callback samples reached the PulseAudio sink in order")


def interact(out, song, env, app=APP, cli=RETAKE):
    """Drive the running window while the normal audio and file workers are active."""
    home = Path(env["RETAKE_HOME"])
    mixer = Path(song, "mixer.json")
    previous_master = json.loads(mixer.read_bytes())["master"]
    # Simulate a launch after unplugging a previously selected interface.
    (home / "settings.json").write_text(json.dumps({
        "audio_device": "Unplugged audio interface", "midi_device": "Unplugged controller"
    }), encoding="utf-8")
    folder = home / "Mélodie mixes"
    folder.mkdir()
    (folder / "not-a-directory").write_bytes(b"keep")
    previous = folder / "how-low-60s-take-1.wav"
    previous.write_bytes(b"old mix")
    code, text = run([app, song, "--probe-ui", str(folder), "--trace",
                      "--size", "1440x900"], env, 120)
    print(text)
    Path(out, "interactions.log").write_text(text, encoding="utf-8")
    check(code == 0 and "UI completed: Exported " in text, "the running window completed the interaction script")
    check("Instrument audition reached device" in text, "unarmed instrument preview through the output callback")
    check("UI step 18 passed" in text, "two offscreen COMP windows, cross-strip drag, Space, Escape and removal")
    saved = json.loads(mixer.read_bytes())
    prefix = "UI master before drag "
    before = json.loads(next(line[len(prefix):] for line in text.splitlines() if line.startswith(prefix)))
    free = next(slot for slot in ("comp", "comp@2", "comp@3", "comp@4") if slot not in before)
    check(saved["master_chain"] == before[:1] + [free] + before[1:]
          and saved["master"][free.replace("comp", "comp_on")]["held"]
          and saved["lane_chains"]["bass"] == [] and saved["lanes"]["bass"]["comp_on@2"]["value"] == 0,
          "saved plugin move and held powers")
    if "comp" in before and "comp_on" in previous_master:
        check(saved["master"]["comp_on"] == previous_master["comp_on"], "existing master compressor preserved")
    settings = json.loads((home / "settings.json").read_bytes())
    check(not settings.get("audio_device") and not settings.get("midi_device"),
          "disconnected devices replaced by system output and all MIDI inputs")
    check(settings.get("buffer_frames") == 256 and settings.get("midi_channel") == 1,
          "the Audio and MIDI choices persisted")
    mark = json.loads(Path(song, "marks", "001.json").read_bytes())
    check(mark["words"] == "Bring the bass forward" and mark["state"] == "working",
          "the typed mark reached the song folder")
    code, text = run([cli, "next", "--song", song, "--timeout", "10"], env, 120)
    check(code == 0 and "Bring the bass forward" in text, "the CLI received the window's mark")
    check(previous.read_bytes() == b"old mix" and (folder / "not-a-directory").read_bytes() == b"keep",
          "export preserved existing files")
    dest = folder / "how-low-60s-take-1 (2).wav"
    check(set(folder.glob("*.wav")) == {previous, dest}, "one WAV written after cancel, failure and retry")
    frames = json.loads(Path(song, "cache", "001", "render.json").read_bytes())["frames"]
    actual = (os.path.getsize(dest) - 44) // 8
    if not frames + audio_checks.RATE <= actual <= frames + 30 * audio_checks.RATE:
        raise AssertionError("export outside the effect tail bounds")
    audio_checks.exported(dest, actual)
    print("ok   exported full-length stereo audio")


if __name__ == "__main__":
    main()
