#!/usr/bin/env python3
"""End-to-end tests of the retake tool without the window.

Each scenario works in its own copy of Retake in a temporary folder, so the real song is
never touched. What the window would do to the song folder is done by tests/appsim, which
calls the same retake.song functions.

    python3 tests/e2e.py            all scenarios, in parallel
    python3 tests/e2e.py flow held  some of them
"""
import array, concurrent.futures, hashlib, json, os, random, shutil, signal, subprocess
import sys, tempfile, time, traceback
from pathlib import Path

import hand_scenarios

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The CLI builds songs from these source packages in each isolated installation.
EXE = ".exe" if os.name == "nt" else ""
RENDER_PACKAGES = ["song", "engine", "instruments"]


def sh(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=240, **kw)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def check(cond, what):
    if not cond:
        raise AssertionError(what)


def make_template(base):
    """A copy of the tool with freshly built `retake` and `appsim`."""
    t = os.path.join(base, "template")
    packages = [*RENDER_PACKAGES, "mixer", "checks", "cli", "tests/appsim"]
    for part in [*packages, "songs/how-low-60s"]:
        shutil.copytree(os.path.join(ROOT, part), os.path.join(t, part),
                        ignore=shutil.ignore_patterns("cache", ".retake", ".blood"))
    shutil.copytree(os.path.join(ROOT, "tests/how-low"), os.path.join(t, "songs/how-low"),
                    ignore=shutil.ignore_patterns("cache", ".retake"))
    members = json.dumps([*packages, "songs/how-low"])
    write(os.path.join(t, "workspace.blood"), f'Workspace {{ members: {members}, toolchain: "0.0.29" }}\n')
    # Extract only the `sounds` lock entry so isolated song/CLI templates do not carry `ui`.
    root_lock = read(os.path.join(ROOT, "package.lock")).decode("utf-8")
    sounds_entry = ""
    start = root_lock.find('    LockedDep {\n      name: "sounds"')
    if start != -1:
        end = root_lock.find("\n    }", start)
        if end != -1:
            sounds_entry = root_lock[start:end + len("\n    }")]
    if sounds_entry:
        write(os.path.join(t, "package.lock"), f"Lock {{\n  deps: [\n{sounds_entry}\n  ]\n}}\n")
    build_env = dict(os.environ)
    if not build_env.get("BLOOD_CPU", "").strip():
        build_env["BLOOD_CPU"] = "native"
    for entry, out in [("retake.cli.main", "retake"), ("retake.appsim.main", "appsim")]:
        done = sh(["blood", "build", "--release", entry, "-o", "build/" + out + EXE], cwd=t, env=build_env)
        check(done.returncode == 0, done.stdout + done.stderr)
    pristine(os.path.join(t, "songs/how-low"))
    return t


def open_scenario(c):
    """`retake open`, with a stand-in for the window that records its argument."""
    c.install_window()
    # A song from before changes went live by themselves: two takes, one mark
    # that waits for a decision, no renders.
    shutil.rmtree(c.song)
    shutil.copytree(os.path.join(ROOT, "tests/how-low"), c.song,
                    ignore=shutil.ignore_patterns("cache", ".retake"))
    waiting = c.load("marks/001.json")
    check(waiting["offered_take"] == 2, waiting)
    waiting["state"] = "ready"
    write(c.path("marks/001.json"), json.dumps(waiting))
    write(c.path("takes/current"), "1")
    c.retake("open")
    check(os.path.samefile(read(c.path(".retake/opened")).decode(), c.song), "the window got another folder")
    for take in ("001", "002"):
        check(os.path.exists(c.path("cache", take, "render.json")), "no render for " + take)
    check(read(c.path("cache/001/snare.f32")) != read(c.path("cache/002/snare.f32")), "same snare")
    check(c.takes() == ["001", "002"], c.takes())
    done = c.load("marks/001.json")
    check(done["state"] == "kept" and read(c.path("takes/current")).strip() == b"2", "take 2 is not live")
    c.app("undo", 1)
    c.edit("song.json", '"tempo": 140', '"tempo": 138')
    c.retake("open")
    check(c.takes() == ["001", "002", "003"], c.takes())
    check(read(c.path("takes/current")).strip() == b"3", "the hand edit is not the current take")
    check(os.path.exists(c.path("cache/003/render.json")), "no render for the hand edit")


def pristine(song):
    """Puts the shipped song back to its first version, without marks."""
    first = os.path.join(song, "takes/001")
    if os.path.isdir(first):
        shutil.copy(os.path.join(first, "song.json"), os.path.join(song, "song.json"))
        for name in os.listdir(os.path.join(first, "instruments")):
            shutil.copy(os.path.join(first, "instruments", name),
                        os.path.join(song, "instruments", name.removesuffix(".snapshot")))
    for part in ["takes", "marks", "cache", ".retake"]:
        shutil.rmtree(os.path.join(song, part), ignore_errors=True)
    for name in ["mixer.json", "proposals.json"]:
        if os.path.exists(os.path.join(song, name)):
            os.remove(os.path.join(song, name))


class Copy:
    def __init__(self, base, template, name):
        self.root = os.path.join(base, name)
        for part in [*RENDER_PACKAGES, "package.lock", "songs", "build/retake" + EXE, "build/appsim" + EXE]:
            src, dst = os.path.join(template, part), os.path.join(self.root, part)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.isdir(src):
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
        self.song = os.path.join(self.root, "songs", "how-low")
        self.cli = os.path.join(self.root, "build", "retake" + EXE)
        self.sim = os.path.join(self.root, "build", "appsim" + EXE)
        # Keep the compiler's scratch files and cache private to this copy.
        self.env = dict(os.environ, RETAKE_HOME=os.path.join(base, name + "-home"),
                        XDG_CACHE_HOME=os.path.join(self.root, ".cache"))
        # The test song is not the bundled one, so it needs trust.
        write(os.path.join(self.env["RETAKE_HOME"], "trusted"), self.song + "\n")
        self.times = {}

    def path(self, *p):
        return os.path.join(self.song, *p)

    def install_window(self):
        shutil.copy2(self.sim, os.path.join(self.root, "build", "retake-app" + EXE))

    def cmd(self, *args, song=None):
        return [self.cli, *args, "--song", song or self.song]

    def retake(self, *args, code=0, song=None):
        start = time.time()
        done = sh(self.cmd(*args, song=song), env=self.env)
        self.times.setdefault(args[0], []).append(time.time() - start)
        check(done.returncode == code,
              f"retake {' '.join(args)}: exit {done.returncode}, expected {code}\n{done.stdout}{done.stderr}")
        return done.stdout + done.stderr

    def next(self, *extra):
        out = self.retake("next", "--timeout", "60", *extra)
        return json.loads(out[out.index("{"):out.rindex("}") + 1])

    def app(self, verb, *args):
        done = sh([self.sim, verb, self.song, *map(str, args)])
        check(done.returncode == 0, done.stderr)
        return done.stderr.strip().split(".")[-1]

    def choose(self, mark, scope):
        """What the scope menu of the window does. Returns what became of the choice."""
        return self.app("scope", mark, scope)

    def mark(self, start, end, lanes, words):
        self.app("mark", start, end, lanes, words)

    def load(self, *p):
        return json.loads(read(self.path(*p)))

    def edit(self, rel, old, new):
        text = read(self.path(rel)).decode()
        check(old in text, f"{rel} has no {old!r}")
        write(self.path(rel), text.replace(old, new))

    def sources(self):
        """Every file a take stores."""
        names = ["song.json"] + ["instruments/" + n for n in sorted(os.listdir(self.path("instruments")))]
        return {n: read(self.path(n)) for n in names}

    def note(self, pattern, at, sound=None, drop=False, **change):
        """Changes or removes one note of one pattern in song.json."""
        song = self.load("song.json")
        notes = [p for p in song["patterns"] if p["name"] == pattern][0]["notes"]
        found = [n for n in notes if n["at"] == at and n.get("sound") == sound]
        check(len(found) == 1, (pattern, at, sound, found))
        if drop:
            notes.remove(found[0])
        found[0].update(change)
        write(self.path("song.json"), json.dumps(song))

    def shorten_snare(self):
        self.edit("instruments/drums.blood", "Sound.new(0.34)", "Sound.new(0.26)")
        self.edit("instruments/drums.blood", "fall(s, 0.085)", "fall(s, 0.05)")

    def takes(self):
        return sorted(n for n in os.listdir(self.path("takes")) if n.isdigit())


def samples(path):
    a = array.array("f")
    a.frombytes(read(path))
    return a


def instrument_patches(c):
    """A kit edit and a synth edit reach the renderer and prepared keys, then undo exactly."""
    drums = dict(id="kit", name="Drums", sounds=["rt_808_bd", "rt_808_sd"])
    keys = dict(id="keys", name="Keys", sounds=["rt_juno_strings"])
    model = dict(format=1, name="Panel check", engine_version="0.1.0", tempo=120, beats_per_bar=4,
                 sections=[dict(name="Check", bars=1)], lanes=[drums, keys],
                 patterns=[dict(name="Hit", lane="kit", bars=1,
                                notes=[dict(at="1.1.1", len=1), dict(at="1.3.1", len=1, sound="rt_808_sd")]),
                           dict(name="Note", lane="keys", bars=1, notes=[dict(at="1.1.1", len=2, pitch="C4")])],
                 arrangement=[dict(pattern=name, bar=1, times=1) for name in ("Hit", "Note")])
    original = json.dumps(model, indent=2) + "\n"
    write(c.path("song.json"), original)
    request = c.path(".retake/hand.json")

    def run(verb, *args):
        done = sh([c.cli, verb, c.song, *args], env=c.env)
        check(done.returncode == 0, done.stdout + done.stderr)

    def edit(lane, name, value, restore=None):
        source = lane["sounds"][0]
        patches = [dict(sound=id_, params=[dict(name=name, value=value)]) for id_ in lane["sounds"]]
        change = dict(add=restore is None, lane=lane, voice=dict(source=source, target=source, patches=patches))
        if restore is not None:
            change["restore"] = restore
        write(request, json.dumps(dict(ops=[dict(Track=dict(edit=change))], keep=[1, 2, 3])))
        run("hand", request)

    def prepared(folder, silent):
        run("prepare", "kit", "rt_808_bd", c.path(folder), "36", "37")
        for key in ("36", "37"):
            audio = samples(c.path(folder, key + ".f32"))
            check(audio and any(audio) != silent, f"wrong level on {folder} key {key}")

    write(request, "{}")
    run("hand", request)
    run("rebuild", "1")
    check(any(samples(c.path("cache/001/kit.f32"))), "silent factory kit")
    edit(drums, "level", 0.0)
    muted = read(c.path("song.json")).decode()
    check(c.load("song.json")["patterns"] == model["patterns"], "editing a kit changed the notes")
    check(not any(samples(c.path("cache/002/kit.f32"))), "failed to apply both drum levels")
    check(read(c.path("cache/002/keys.f32")) == read(c.path("cache/001/keys.f32")), "kit edit changed the synth")
    prepared("muted", True)
    edit(keys, "vcf_freq", 0.04)
    check(read(c.path("cache/003/keys.f32")) != read(c.path("cache/002/keys.f32")), "filter edit had no effect")
    check(read(c.path("cache/003/kit.f32")) == read(c.path("cache/002/kit.f32")), "filter edit changed the kit")
    edit(keys, "vcf_freq", 0.04, muted)
    check(read(c.path("song.json")) == muted.encode(), "synth undo lost the kit edit")
    edit(drums, "level", 0.0, original)
    check(read(c.path("song.json")) == original.encode(), "undo did not restore the original score")
    prepared("factory", False)


def track_restore(c):
    """Restoring a lane makes a fresh, playable take and leaves both inputs intact."""
    c.install_window()
    c.retake("open")
    src = c.load("song.json")
    now = c.load("song.json")
    now["tempo"] = 138
    now["lanes"][0]["name"] = "New voice"
    now["lanes"][1]["name"] = "Muted chords"
    for pattern in now["patterns"]:
        if pattern["lane"] == "chords":
            pattern["notes"] = []
    write(c.path("song.json"), json.dumps(now))
    c.retake("open")
    check(current_take(c) == 2, c.takes())
    inputs = [read(c.path(f"takes/{i:03}/song.json")) for i in [1, 2]]
    command = [c.cli, "restore-track", c.song, "2", "1", "chords"]
    denied = sh(command, env=dict(c.env, RETAKE_HOME=os.path.join(c.root, "empty-home")))
    check(denied.returncode != 0 and "not trusted" in denied.stderr, denied)
    working = read(c.path("song.json")).decode()
    write(c.path("song.json"), working + " ")
    dirty = sh(command, env=c.env)
    check(dirty.returncode != 0 and read(c.path("song.json")).decode() == working + " ", dirty)
    write(c.path("song.json"), working)
    check(current_take(c) == 2 and len(c.takes()) == 2, c.takes())
    done = sh(command, env=c.env)
    check(done.returncode == 0, done.stderr)
    check(current_take(c) == 3 and c.load("takes/003/take.json")["parent"] == 2, c.takes())
    check(c.load("song.json") == c.load("takes/003/song.json"), "working song does not match take")
    src["tempo"] = now["tempo"]
    src["lanes"][0] = now["lanes"][0]
    check(c.load("song.json") == src, "wrong tracks changed")
    check(inputs == [read(c.path(f"takes/{i:03}/song.json")) for i in [1, 2]], "rewrote history")
    check(read(c.path("cache/003/chords.f32")) != read(c.path("cache/002/chords.f32")), "silent restore")
    check(read(c.path("cache/003/kick.f32")) == read(c.path("cache/002/kick.f32")), "changed unrelated audio")
    # Both manifests survive, but the lane files are incomplete. Rebuild
    # distinct scores concurrently and check that each cache got its own audio.
    paths = [Path(c.path(f"cache/{i:03}/chords.f32")) for i in [1, 2]]
    expected = [hashlib.sha256(path.read_bytes()).digest() for path in paths]
    paths[0].unlink()
    paths[1].write_bytes(b"short")
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda i: sh([c.cli, "rebuild", c.song, str(i)], env=c.env), [1, 2]))
    for result in results:
        check(result.returncode == 0, result.stderr)
    check([hashlib.sha256(path.read_bytes()).digest() for path in paths] == expected, "crossed rebuilds")
    stale = sh(command, env=c.env)
    check(stale.returncode != 0 and current_take(c) == 3 and len(c.takes()) == 3, stale)
    for base in range(3, 8):
        result = sh([c.cli, "restore-track", c.song, str(base), str(1 + base % 2), "chords"], env=c.env)
        check(result.returncode == 0 and current_take(c) == base + 1, result.stderr)
    kept = [i for i in range(3, 9) if os.path.exists(c.path(f"cache/{i:03}/render.json"))]
    check(len(kept) == 4 and 8 in kept, kept)


def portable_takes(c):
    """Edit a relocated project, then race two readers rebuilding the same older take."""
    moved = os.path.join(c.root, "songs", "Mélodie & 東京 01")
    os.rename(c.song, moved)
    c.song = moved
    # Keep both the project and preferences outside the default locations.
    c.env["RETAKE_HOME"] = os.path.join(c.root, "Studio settings Ω")
    trusted = sh([c.cli, "trust", c.song], env=c.env)
    check(trusted.returncode == 0, trusted.stderr)
    for pitch in ("G1", "A1"):
        name, note = hand_scenarios.bass_note(c)
        hand_scenarios.hand(c, [hand_scenarios.change(name, note, pitch=pitch)])
    check(current_take(c) == 3, c.takes())
    old, live = (Path(c.path("cache", n)) for n in ("002", "003"))
    snapshot = c.sources()
    check((old / "bass.f32").read_bytes() != (live / "bass.f32").read_bytes(), "identical edits")

    def contents(folder):
        # .reuse is optional acceleration metadata, absent on a clean rebuild.
        return {p.name: hashlib.sha256(p.read_bytes()).digest() for p in folder.iterdir()
                if p.suffix in (".f32", ".json")}

    expected = contents(old)
    current = contents(live)
    shutil.rmtree(old)
    command = [c.cli, "rebuild", c.song, "2"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: sh(command, env=c.env), range(2)))
    for result in results:
        check(result.returncode == 0, result.stderr)
    check(contents(old) == expected, "concurrent rebuild changed prior audio or metadata")
    check(contents(live) == current, "concurrent rebuild replaced the active render")
    check(current_take(c) == 3 and c.sources() == snapshot, "rebuild changed working files")
    check(not Path(c.path("cache/rebuilding")).exists(), "leftover staging directory")


def replay_cache(c):
    """Rebuild missing playback audio from a trusted snapshot, preserving in-flight edits."""
    c.mark(22.9, 23.6, "snare", "snare too long here")
    mark = c.next()
    c.shorten_snare()
    edited = c.sources()
    before = read(c.path("cache/001/snare.f32"))
    os.rename(c.path("cache/001"), os.path.join(c.root, "old-audio"))
    command = [c.cli, "rebuild", c.song, str(mark["take"])]
    untrusted = dict(c.env, RETAKE_HOME=os.path.join(c.root, "empty-home"))
    denied = sh(command, env=untrusted)
    check(denied.returncode != 0 and "not trusted" in denied.stderr, denied)
    check(not os.path.exists(c.path("cache/001")), "untrusted replay ran the renderer")
    restored = sh(command, env=c.env)
    check(restored.returncode == 0, restored.stderr)
    check(read(c.path("cache/001/snare.f32")) == before, "rebuilt from the working edit")
    check(c.sources() == edited and current_take(c) == 1, "replay changed the song")


def flow(c):
    """mark, next, edit, check, offer; the take is live; then the person undoes it."""
    original = c.sources()
    c.mark(22.9, 23.6, "snare", "snare too long here")
    got = c.next()
    check(got["mark"] == 1 and got["take"] == 1 and got["lanes"] == ["snare"], got)
    check(got["words"] == "snare too long here", got)
    check(got["range"]["from"] == "14.2.2", got["range"])
    m = got["measured"]
    check(-40 < m["loudness"] < -10 and -20 < m["peak"] < -3 and 0.2 < m["snare_tail_s"] < 0.4, m)
    snare = [e for e in got["events"] if e["sound"] == "snare"][0]
    line = int(snare["source"].split(":")[1])
    check('"at"' in read(c.path("song.json")).decode().split("\n")[line - 1], snare)
    check(snare["instrument_source"].startswith("instruments/drums.blood:"), snare)
    mark = c.load("marks/001.json")
    check(mark["claimed"] is True and mark["state"] == "working", mark)
    params = {p["name"]: p for p in snare["params"]}
    check(list(params)[0] == "level" and "noise" in params, list(params))
    check(params["body pitch"]["start"] == 258 and 188 <= params["body pitch"]["end"] < 190, params["body pitch"])
    check(params["level"]["source"].startswith("instruments/drums.blood:"), params["level"])
    curves = c.load("cache/001/curves.json")["curves"]
    check(any(x["name"] == "cutoff" and x["event"].startswith("bass/wob2@") for x in curves), "no wobble cutoff")

    check(got["scope"] == "moment" and got["scope_by_person"] is False, got)
    check(got["allowed"].startswith("Change only snare from 14.2 to 14.4."), got["allowed"])
    c.shorten_snare()
    out = c.retake("check", code=1)
    check("FAIL  reach: the sound changed where the mark does not allow it" in out and "- snare from 5." in out, out)
    out = c.retake("scope", "1", "sound", "The snare sound is too long.")
    check("Change only these sounds: " in out and "snare/snare" in out, out)
    out = c.retake("check")
    check("All checks passed" in out and "FAIL" not in out and "ok    reach: Changed: snare from " in out, out)
    program = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(c.root, "build/work"))
               for f in fs if f == "render" + EXE]
    check(program, "missing compiled renderer")
    stamps = [os.stat(p).st_mtime_ns for p in program]
    c.retake("check")
    check([os.stat(p).st_mtime_ns for p in program] == stamps, "an unchanged song was built again")
    c.retake("offer", "1", "--summary", "Shorter snare tail")

    mark = c.load("marks/001.json")
    check(mark["state"] == "kept" and mark["offered_take"] == 2, mark)
    check(mark["summary"] == "Shorter snare tail", mark)
    check(read(c.path("takes/current")).strip() == b"2", "the offered take is not live")
    check(c.takes() == ["001", "002"], c.takes())
    check(os.path.exists(c.path("cache/002/render.json")), "no render for take 2")
    check(not os.path.exists(c.path("cache/pending")), "pending render left behind")

    for lane in ["voice", "chords", "bass", "kick"]:
        check(read(c.path("cache/001", lane + ".f32")) == read(c.path("cache/002", lane + ".f32")),
              f"{lane} changed")
    old, new = c.load("cache/001/events.json")["events"], c.load("cache/002/events.json")["events"]
    rings = lambda ev: [e["ring_s"] for e in ev if e["sound"] == "snare"]
    check(max(rings(new)) < min(rings(old)) - 0.05, (max(rings(new)), min(rings(old))))
    # In the drop no other hit sounds 0.31 to 0.34 s after a snare; only the old tail does.
    start = [e for e in new if e["sound"] == "snare" and e["at"].startswith("14.")][0]["start_frame"]
    a, b = (start + 14880) * 2, (start + 16320) * 2
    loud = lambda take: max(map(abs, samples(c.path("cache", take, "snare.f32"))[a:b]))
    check(loud("001") > 0.0005 and loud("002") == 0.0, (loud("001"), loud("002")))

    c.mark(1.0, 2.0, "kick", "second")
    c.app("undo", 1)
    check(c.sources() == original, "undo did not restore the files exactly")
    check(c.takes() == ["001", "002"], "undo must not add a take: " + str(c.takes()))
    got = c.next()
    check(got["mark"] == 2 and got["take"] == 1, got)
    check(got["undone"] == [{"mark": 1, "words": "snare too long here", "summary": "Shorter snare tail"}], got)


def live(c):
    """An agent that waits starts at once, never waits for a decision, and takes an undo as work."""
    c.retake("next", "--timeout", "1", code=2)  # renders and caches nothing yet
    c.app("mark", 1.0, 2.0, "kick", "warm up")
    c.next()
    c.retake("stuck", "1", "only a warm-up")
    waiting = subprocess.Popen(c.cmd("next"), env=c.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    check(waiting.poll() is None, "next without a timeout did not wait")
    start = time.time()
    c.mark(22.9, 23.6, "snare", "snare too long here")
    out = waiting.communicate(timeout=30)[0]
    c.times["mark to agent"] = [time.time() - start]
    print(f"      mark to agent {time.time() - start:.2f} s")
    check(json.loads(out)["mark"] == 2 and time.time() - start < 3, "the agent did not start at once")
    # A second mark arrives while the agent works. It needs no decision on the first.
    c.mark(1.0, 2.0, "kick", "kick quieter")
    c.retake("scope", "2", "sound", "Every snare is too long.")
    c.shorten_snare()
    c.retake("check")
    c.retake("offer", "2", "--summary", "Shorter snare tail")
    check(read(c.path("takes/current")).strip() == b"2", "not live")
    got = c.next()
    check(got["mark"] == 3 and got["take"] == 2, got)
    out = c.retake("scope", "3", "sound", "x", code=1)
    check("no note under mark 3" in out, out)
    # The person allows the whole song in the window.
    mark = c.load("marks/003.json")
    write(c.path("marks/003.json"), json.dumps(dict(mark, scope="song", scope_by_person=True)))
    # Undo of mark 2 while the agent edits: the files stay, the undo becomes a request.
    c.edit("instruments/kick.blood", "0.33 * t.gain", "0.3 * t.gain")
    before = c.sources()
    c.app("undo", 2)
    check(c.sources() == before, "undo changed files under the agent")
    c.retake("check")
    c.retake("offer", "3", "--summary", "Quieter kick")
    got = c.next()
    check(got["mark"] == 2 and got["reply"].startswith("Undo this change"), got)


def held(c):
    """A held value never changes through any command, with hand edits in between."""
    mixer = c.path("mixer.json")
    entry = lambda v, h: {"value": v, "held": h}
    state = {"master": {}, "lanes": {"snare": {"level": entry(-8, True)}, "kick": {"level": entry(0, False)}}}
    write(mixer, json.dumps(state))
    c.mark(22.9, 23.6, "snare", "shorter")
    before = read(mixer)
    got = c.next()
    check(got["held"] == ["snare level -8.0"], got["held"])
    check(read(mixer) == before, "next wrote mixer.json")

    # The person moves an unheld fader and takes hold of another while the agent works.
    state["lanes"]["kick"]["level"] = entry(-3, True)
    state["lanes"]["snare"]["tone"] = entry(1, False)
    write(mixer, json.dumps(state))
    hand = read(mixer)
    c.retake("scope", "1", "sound", "Every snare is too long.")
    c.shorten_snare()
    c.retake("check")
    check(read(mixer) == hand, "check wrote mixer.json")
    out = c.retake("propose", "snare", "level", "-2")
    check("only shows as a suggestion" in out, out)
    c.retake("propose", "master", "reverb", "2.5")
    c.retake("propose", "snare", "comp_on", "on")
    c.retake("propose", "snare", "comp_on@2", "on")
    c.retake("propose", "snare", "threshold@2", "-24")
    c.retake("propose", "master", "threshold@4", "-12")
    c.retake("propose", "master", "threshold@5", "-12", code=1)
    c.retake("propose", "snare", "level@2", "-2", code=1)
    c.retake("propose", "snare", "chain", "1", code=1)
    check(read(mixer) == hand, "propose wrote mixer.json")
    proposals = c.load("proposals.json")
    snare = proposals["lanes"]["snare"]
    check(snare["comp_on"] == snare["comp_on@2"] == 1 and snare["threshold@2"] == -24, proposals)
    check(proposals["master"]["threshold@4"] == -12, proposals)
    check(proposals["lanes"]["snare"]["level"] == -2 and proposals["master"]["reverb"] == 2.5, proposals)
    c.retake("propose", "snare", "level", "99", code=1)
    c.retake("propose", "drums", "level", "0", code=1)

    # A held value that no longer matches fails the check.
    state["lanes"]["snare"]["level"] = entry(-2, True)
    write(mixer, json.dumps(state))
    out = c.retake("check", code=1)
    check("FAIL  held: The snare level was held at -8 dB and changed." in out, out)
    c.retake("offer", "1", "--summary", "x", code=1)
    check(c.takes() == ["001"], "a failed check offered a take")
    write(mixer, hand.decode())
    c.retake("check")
    c.retake("offer", "1", "--summary", "Shorter")
    check(read(mixer) == hand, "offer wrote mixer.json")
    c.app("undo", 1)
    check(read(mixer) == hand, "undo wrote mixer.json")
    c.mark(1.0, 2.0, "kick", "more")
    c.next()
    c.retake("ask", "2", "How much more?", "--answer", "a bit", "--answer", "a lot")
    c.app("reply", 2, "a bit")
    check(c.next()["reply"] == "a bit", "the reply did not come back")
    c.retake("stuck", "2", "no idea")
    check(read(mixer) == hand, "ask or stuck wrote mixer.json")


def compile_error(c):
    original = c.sources()
    c.mark(22.9, 23.6, "snare", "shorter")
    c.next()
    c.edit("instruments/drums.blood", "pub fn snare(", "pub fn snare(oops ")
    for attempt in (1, 2, 3):
        out = c.retake("check", code=1)
        check("FAIL  compile" in out and "drums.blood" in out, out)
    check("retake stuck 1" in out, out)
    out = c.retake("offer", "1", "--summary", "x", code=1)
    check("did not pass" in out, out)
    c.retake("stuck", "1", "the snare does not build")
    check(c.sources() == original, "stuck did not restore the song")
    check(c.load("marks/001.json")["state"] == "stuck", "not stuck")
    check(c.takes() == ["001", "002"], "the failed attempt is kept as a take")
    c.retake("next", "--timeout", "1", code=2)


def bad_takes(c):
    """Clipping, lost sound, a forbidden file, and an edit after the check."""
    c.mark(22.9, 23.6, "snare", "louder")
    c.next()
    good = c.sources()
    c.edit("instruments/kick.blood", "0.33 * t.gain", "3.3 * t.gain")
    out = c.retake("check", code=1)
    check("FAIL  clipping: kick:" in out, out)
    c.retake("offer", "1", "--summary", "x", code=1)

    c.edit("instruments/kick.blood", "3.3 * t.gain", "0.0 * t.gain")
    out = c.retake("check", code=1)
    check("FAIL  lost sound" in out and "kick (not marked)" in out, out)

    write(c.path("instruments/kick.blood"), good["instruments/kick.blood"].decode())
    rules = read(c.path("rules.json")).decode()
    write(c.path("rules.json"), '{"rules":[]}')
    out = c.retake("check", code=1)
    check("FAIL  scope: you changed rules.json" in out, out)
    write(c.path("rules.json"), rules)

    c.retake("scope", "1", "sound", "Every snare is too long.")
    c.shorten_snare()
    c.retake("check")
    c.edit("instruments/drums.blood", "fall(s, 0.05)", "fall(s, 0.04)")
    out = c.retake("offer", "1", "--summary", "x", code=1)
    check("changed after the check" in out, out)
    check(c.takes() == ["001"], c.takes())


def killed(c):
    """Terminate the whole process tree in the middle of each step."""
    def cut(delay, *args):
        p = subprocess.Popen(c.cmd(*args), env=c.env, start_new_session=os.name != "nt",
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(delay)
        if p.poll() is None:
            if os.name == "nt":
                # Terminate descendants too, including a compiler or renderer.
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=30)
            else:
                os.killpg(p.pid, signal.SIGKILL)
        p.wait(timeout=30)

    c.mark(22.9, 23.6, "snare", "shorter")
    for delay in (0.05, 0.6, 1.4):
        cut(delay, "next")
        c.load("marks/001.json")  # never torn
    check(c.next()["mark"] == 1, "the mark is handed out again after a cut next")
    c.retake("scope", "1", "sound", "Every snare is too long.")

    c.shorten_snare()
    for delay in (0.05, 0.4, 0.9, 1.3):
        shutil.rmtree(c.path(".retake/check.json"), ignore_errors=True)
        cut(delay, "check")
        if os.path.exists(c.path(".retake/check.json")):
            check(c.load(".retake/check.json")["passed"] is True, "a cut check left a wrong result")
    c.retake("check")
    saved = {n: read(c.path(n)) for n in ["marks/001.json", ".retake/claim.json", ".retake/check.json"]}
    random.seed(7)
    for _ in range(8):
        cut(random.uniform(0.005, 0.06), "offer", "1", "--summary", "Shorter")
        if c.load("marks/001.json")["state"] == "kept":
            break
    c.retake("offer", "1", "--summary", "Shorter")
    mark = c.load("marks/001.json")
    check(mark["state"] == "kept" and mark["offered_take"] == 2, mark)
    check(c.takes() == ["001", "002"], c.takes())
    check(os.path.exists(c.path("cache/002/render.json")), "render lost")
    # A cut between "mark ready" and "take live": next finishes the step.
    write(c.path("marks/001.json"), json.dumps(dict(mark, state="ready")))
    write(c.path("takes/current"), "1\n")
    c.retake("next", "--timeout", "1", code=2)
    check(c.load("marks/001.json")["state"] == "kept", "next did not finish the offer")
    check(read(c.path("takes/current")).strip() == b"2", "the take is not live after next")
    # The state a cut between "render moved" and "mark saved" leaves.
    write(c.path("takes/current"), "1\n")
    for n, data in saved.items():
        write(c.path(n), data.decode())
    c.retake("offer", "1", "--summary", "Shorter")
    check(c.load("marks/001.json")["offered_take"] == 2 and c.takes() == ["001", "002"], c.takes())


def safety(c):
    """Trust, links, terminal escapes, paths."""
    other = os.path.join(os.path.dirname(c.root), "someone-elses-song")
    shutil.copytree(c.song, other)
    out = c.retake("next", "--timeout", "1", code=2, song=c.song)
    check("no mark waiting" in out, out)
    words = "\x1b[31mred\u009b2J\u202eevil $(touch PWNED) '; rm -rf x"
    write(os.path.join(other, "marks/001.json"), json.dumps(
        {"id": 1, "state": "working", "take": 0, "words": words, "lanes": ["snare"],
         "range": {"from": "14.1.1", "to": "14.4.1", "seconds": [22.3, 23.6]}}))
    out = c.retake("next", "--timeout", "1", code=1, song=other)
    check("not trusted" in out and "retake trust" in out, out)
    check(not os.path.exists(os.path.join(c.root, "build/work")) or
          len(os.listdir(os.path.join(c.root, "build/work"))) <= 2, "an untrusted song was built")
    c.retake("trust", song=other)
    out = c.retake("next", "--timeout", "60", song=other)
    for bad in ["\x1b", "\u009b", "\u202e"]:
        check(bad not in out, f"{bad!r} reached the terminal")
    check("PWNED" in out and not os.path.exists(os.path.join(other, "PWNED")), "shell text")
    out = c.retake("next\x1b[2J", code=1)
    check("\x1b" not in out, "escape in an error")

    secret = os.path.join(os.path.dirname(c.root), "secret.blood")
    write(secret, "namespace x\n")
    os.symlink(secret, os.path.join(other, "instruments", "extra.blood"))
    out = c.retake("check", code=1, song=other)
    check("is a link" in out, out)
    out = c.retake("check", code=1, song="/nonexistent")
    check("no such folder" in out and out.count("\n") == 1, out)


def exact(c):
    """A kept take, made again after its cache is deleted, is the same byte for byte."""
    c.mark(22.9, 23.6, "snare", "shorter")
    c.next()
    c.retake("scope", "1", "sound", "Every snare is too long.")
    c.shorten_snare()
    c.retake("check")
    c.retake("offer", "1", "--summary", "Shorter")

    def rebuilt(take):
        folder = c.path("cache", take)
        first = {n: read(os.path.join(folder, n)) for n in sorted(os.listdir(folder))}
        check({"events.json", "curves.json", "snare.f32", "voice.f32"} <= set(first), list(first))
        shutil.rmtree(folder)
        c.mark(1.0, 2.0, "kick", "again")
        c.next()  # renders the current take
        check(sorted(os.listdir(folder)) == list(first), os.listdir(folder))
        for name, data in first.items():
            check(read(os.path.join(folder, name)) == data, f"take {take}: {name} is not the same")

    rebuilt("002")  # made from the working folder by check
    c.retake("stuck", "2", "only a test")
    write(c.path("takes/current"), "1\n")
    pristine_song = c.path("takes/001/song.json")
    shutil.copy(pristine_song, c.path("song.json"))
    rebuilt("001")


def reach(c):
    """The reach check, with the real render."""
    original = c.sources()

    def back():
        for name, data in original.items():
            write(c.path(name), data.decode())

    def failed(*places):
        out = c.retake("check", code=1)
        check("FAIL  reach" in out, out)
        for place in places:
            check("- " + place in out, out)
        back()
        return out

    c.mark(22.9, 23.6, "snare", "snare too long here")  # the moment scope
    c.next()
    check("No lane sounds different." in c.retake("check"), "an unchanged song has a change")
    c.note("outro_drums", "1.1.1", "openhat", level=-13)  # one quiet note, 1 dB
    failed("snare from 35.1")
    c.note("outro_bass", "1.1.1", "eight08", pitch="G1")
    failed("bass from 35.1")
    c.edit("song.json", '"tempo": 140', '"tempo": 141')
    check("the tempo, the length or a section changed" in c.retake("check", code=1), "tempo")
    back()


def reach_scope(c):
    """Who chooses the scope, and what the scope `sound` allows."""
    original = c.sources()

    def back():
        for name, data in original.items():
            write(c.path(name), data.decode())

    def failed(*places):
        out = c.retake("check", code=1)
        check("FAIL  reach" in out, out)
        for place in places:
            check("- " + place in out, out)
        back()
        return out

    c.mark(22.9, 23.6, "snare", "snare too long here")
    c.next()
    out = c.retake("scope", "1", "song", "everything", code=1)
    check("only the person" in out and "retake ask" in out, out)
    c.retake("scope", "1", "all", "x", code=1)
    # The window: the person chooses. It survives a second `next`.
    mark = c.load("marks/001.json")
    write(c.path("marks/001.json"), json.dumps(dict(mark, scope="moment", scope_by_person=True)))
    out = c.retake("scope", "1", "sound", "All snares.", code=1)
    check("the person set the scope moment" in out, out)
    c.retake("scope", "1", "moment", "Only this snare.")
    got = c.next()
    check((got["scope"], got["scope_by_person"], got["reading"]) == ("moment", True, "Only this snare."), got)

    # A scope that changes after the check needs a new check.
    mark = c.load("marks/001.json")
    write(c.path("marks/001.json"), json.dumps(dict(mark, scope="song")))
    c.note("outro_drums", "1.1.1", "openhat", level=-13)
    check("The scope" not in c.retake("check"), "song scope")
    write(c.path("marks/001.json"), json.dumps(mark))
    out = c.retake("offer", "1", "--summary", "x", code=1)
    check("the scope changed after the check" in out, out)
    back()

    # The sound scope: the same sound elsewhere, but no other sound of the lane.
    write(c.path("marks/001.json"), json.dumps(dict(mark, scope="sound")))
    c.shorten_snare()
    c.retake("check")
    c.edit("instruments/drums.blood", "fall(s, 0.008)", "fall(s, 0.007)")  # the rim
    failed("snare from 5.")
    c.retake("stuck", "1", "only a test")


def reach_undo(c):
    """A mono neighbor, and the undo of an older change within the reach of its own mark."""
    original = c.sources()
    # A mono voice note is cut by the next one. Without that one, its release rings on.
    c.mark(18.7, 19.0, "voice", "no jump here")
    c.next()
    c.note("build_voice", "1.4.3", drop=True)
    out = c.retake("check")
    check("ok    reach: Changed: voice from 11.4" in out, out)
    c.retake("offer", "1", "--summary", "No jump")

    # A later change, then an undo of the voice change. Its reach is that of its own mark.
    c.mark(58.4, 59.0, "kick", "kick softer")
    c.next()
    c.note("outro_kick", "1.1.1", level=-2)
    c.retake("check")
    c.retake("offer", "2", "--summary", "Softer kick")
    c.app("undo", 1)
    got = c.next()
    check(got["mark"] == 1 and got["reply"].startswith("Undo this change"), got)
    song = c.load("song.json")
    old = json.loads(original["song.json"])
    for i, p in enumerate(old["patterns"]):
        if p["name"] == "build_voice":
            song["patterns"][i] = p
    write(c.path("song.json"), json.dumps(song))
    c.retake("check")
    c.retake("offer", "1", "--summary", "The jump is back")
    c.retake("next", "--timeout", "1", code=2)


def reach60(c):
    """The reach check on the 60 s song."""
    c.song = os.path.join(c.root, "songs", "how-low-60s")
    c.retake("trust")
    c.mark(13.7, 14.2, "hats", "hats a bit louder here")
    c.next()
    c.note("hats uk garage end", "1.1.2", "hat", level=-9.5)
    out = c.retake("check")
    check("ok    reach: Changed: hats " in out, out)
    c.note("hats finale", "1.1.3", "hat", level=-14.1)  # one quiet note, 1 dB
    out = c.retake("check", code=1)
    check("FAIL  reach" in out and "- hats at 25.1" in out, out)


def current_take(c):
    return int(read(c.path("takes/current")).strip())


def kick_change(c):
    """One kick of the outro, 2 dB softer: a change inside the moment of a mark at 58.4 s."""
    c.note("outro_kick", "1.1.1", level=-2)


def kick_everywhere(c):
    c.edit("instruments/kick.blood", "0.33 * t.gain", "0.3 * t.gain")


def scope_in_work(c):
    """The person changes the scope while the agent works: the agent must confirm."""
    c.mark(58.4, 59.0, "kick", "kick softer")
    c.next()
    c.retake("scope", "1", "moment", "You want this kick softer.")
    kick_everywhere(c)
    check("FAIL  reach" in c.retake("check", code=1), "the moment scope")
    check(c.choose(1, "song") == "Confirm", "not in work")
    mark = c.load("marks/001.json")
    check(mark["claimed"] and mark["state"] == "working" and mark["scope"] == "song" and mark["scope_by_person"], mark)
    for _ in range(3):
        out = c.retake("check", code=1)
        check("FAIL  scope: the person changed the scope to song. The person lets you change the whole song." in out, out)
        check("Confirm the scope" in out and "retake stuck" not in out and out.count("FAIL") == 1, out)
    check("did not pass" in c.retake("offer", "1", "--summary", "x", code=1), "offer before the confirm")
    out = c.retake("scope", "1", "sound", "All kicks.", code=1)
    check("the person set the scope song" in out, out)
    c.retake("scope", "1", "song", "You want the kick softer in the whole song.")
    check("All checks passed" in c.retake("check"), "after the confirm")
    # A choice after the check needs a new confirm and a new check.
    check(c.choose(1, "moment") == "Confirm", "back to the moment")
    out = c.retake("offer", "1", "--summary", "x", code=1)
    check("the person changed the scope" in out, out)
    check(c.choose(1, "song") == "Confirm", "song again")
    c.retake("scope", "1", "song", "The whole song.")
    c.retake("check")
    c.retake("offer", "1", "--summary", "Softer kick")
    check(current_take(c) == 2 and c.load("marks/001.json")["scope_unconfirmed"] is False, c.takes())


def scope_wider(c):
    """A live change gets a wider scope; two undos take back the two parts in order."""
    original = c.sources()
    c.mark(58.4, 59.0, "kick", "kick softer")
    c.next()
    c.retake("scope", "1", "moment", "You want this kick softer.")
    kick_change(c)
    c.retake("check")
    c.retake("offer", "1", "--summary", "Softer kick")
    first = c.sources()
    # Back to the old scope before an agent took it: the extension ends.
    check(c.choose(1, "song") == "Wider" and c.choose(1, "moment") == "Dropped", "dropped")
    mark = c.load("marks/001.json")
    check((mark["state"], mark["take"], mark["offered_take"]) == ("kept", 1, 2) and "earlier" not in mark, mark)
    check(c.choose(1, "song") == "Wider", "wider")
    mark = c.load("marks/001.json")
    check(mark["state"] == "working" and not mark["claimed"] and "offered_take" not in mark, mark)
    check(mark["earlier"][0]["offered_take"] == 2 and "chose the scope song" in mark["reply"], mark)
    check(current_take(c) == 2 and c.sources() == first, "the present take must stay")
    got = c.next()
    check((got["take"], got["scope"], got["scope_by_person"]) == (2, "song", True), got)
    check("Extend your change" in got["reply"], got["reply"])
    check("nothing changed" in (c.retake("check") and c.retake("offer", "1", "--summary", "x", code=1)), "no change")
    kick_everywhere(c)
    c.retake("check")
    c.retake("offer", "1", "--summary", "All kicks softer")
    mark = c.load("marks/001.json")
    check(current_take(c) == 3 and (mark["take"], mark["offered_take"]) == (2, 3), mark)
    c.app("undo", 1)
    mark = c.load("marks/001.json")
    check(current_take(c) == 2 and c.sources() == first, "the first undo takes back the extension")
    check((mark["state"], mark["take"], mark["offered_take"], mark["summary"], mark["scope"])
          == ("kept", 1, 2, "Softer kick", "moment"), mark)
    check("earlier" not in mark, mark)
    c.app("undo", 1)
    check(current_take(c) == 1 and c.sources() == original, "the second undo takes back the first change")
    check(c.load("marks/001.json")["state"] == "rejected", "undone")


def scope_hand_between(c):
    """A hand edit between the change and its extension stays in its place in the order."""
    original = c.sources()
    c.mark(58.4, 59.0, "kick", "kick softer")
    c.next()
    c.retake("scope", "1", "moment", "You want this kick softer.")
    kick_change(c)
    c.retake("check")
    c.retake("offer", "1", "--summary", "Softer kick")
    name, note = hand_scenarios.bass_note(c)
    text = hand_scenarios.note_text(c, note)
    edit = hand_scenarios.change(name, note, pitch="G1")
    hand_scenarios.hand(c, [edit])
    edited = c.sources()
    check(current_take(c) == 3, c.takes())
    check(c.choose(1, "song") == "Wider", "a wider scope is possible for an older change")
    check(c.next()["take"] == 3, "the agent starts from the take with the hand edit")
    kick_everywhere(c)
    check("All checks passed" in c.retake("check"), "check")
    c.retake("offer", "1", "--summary", "All kicks softer")
    check(current_take(c) == 4, c.takes())
    c.app("undo", 1)
    check(current_take(c) == 3 and c.sources() == edited, "the extension goes first")
    hand_scenarios.hand(c, [{"pattern": name, "before": edit["after"], "after": note, "restore": text}])
    check(current_take(c) == 2, "then the hand edit")
    c.app("undo", 1)
    check(current_take(c) == 1 and c.sources() == original, "then the first change")


def scope_narrower(c):
    """A narrower scope takes the change back first; the reach check then uses that take."""
    original = c.sources()
    c.mark(58.4, 59.0, "kick", "kick softer")
    c.next()
    c.retake("scope", "1", "sound", "The kick is too loud.")
    kick_everywhere(c)
    c.retake("check")
    c.retake("offer", "1", "--summary", "Softer kicks")
    check(c.choose(1, "moment") == "Narrower", "narrower")
    mark = c.load("marks/001.json")
    check(current_take(c) == 1 and c.sources() == original, "the change is taken back")
    check(mark["state"] == "working" and not mark["claimed"] and mark["scope"] == "moment", mark)
    check("summary" not in mark and "took your change back" in mark["reply"], mark)
    got = c.next()
    check((got["take"], got["scope"]) == (1, "moment"), got)
    check("the person set the scope moment" in c.retake("scope", "1", "sound", "x", code=1), "kept scope")
    kick_everywhere(c)
    out = c.retake("check", code=1)
    check("FAIL  reach" in out and "- kick from " in out, out)
    for name, data in original.items():
        write(c.path(name), data.decode())
    kick_change(c)
    c.retake("check")
    c.retake("offer", "1", "--summary", "This kick softer")
    check(current_take(c) == 3, c.takes())
    c.app("undo", 1)
    check(current_take(c) == 1 and c.sources() == original, "one undo gives the first version")


def scope_newer_change(c):
    """A narrower scope is not possible below a newer change."""
    c.mark(58.4, 59.0, "kick", "kick softer")
    c.next()
    c.retake("scope", "1", "sound", "The kick is too loud.")
    kick_everywhere(c)
    c.retake("check")
    c.retake("offer", "1", "--summary", "Softer kicks")
    c.mark(22.9, 23.6, "snare", "shorter")
    c.next()
    c.retake("scope", "2", "sound", "Every snare is too long.")
    c.shorten_snare()
    c.retake("check")
    c.retake("offer", "2", "--summary", "Shorter snare")
    before, files = read(c.path("marks/001.json")), c.sources()
    check(c.choose(1, "moment") == "Refused", "narrower below a newer change")
    check(read(c.path("marks/001.json")) == before and c.sources() == files, "a refused choice changed files")
    check(c.choose(1, "sound") == "Same" and c.choose(1, "song") == "Wider", "wider stays possible")


def update(c):
    """A shallow installation updates itself from another folder without losing songs."""
    archive = sh([c.cli, "update"], cwd=c.root, env=c.env)
    check(archive.returncode == 1 and "no Git checkout" in archive.stderr, "updated a source archive")
    origin = Path(c.root, "upstream")
    install = Path(c.root, "custom install")
    origin.mkdir()

    def git(*args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                        "-c", "commit.gpgsign=false", *args], cwd=origin, check=True, timeout=30)

    git("init", "-q", "-b", "main")
    write(origin / "engine/render.blood", "first\n")
    git("add", ".")
    git("commit", "-qm", "first")
    git("clone", "-q", "--depth", "1", origin.as_uri(), str(install))
    (install / "build").mkdir()
    cli = shutil.copy2(c.cli, install / "build")
    song = install / "songs/my song/song.json"
    write(song, "mine\n")

    def run(*args, code=0):
        done = sh([cli, "update", *args], cwd=c.root, env=c.env)
        check(done.returncode == code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    # Only the fetched revision has an installer. Fail once to exercise a retry
    # after Git has already advanced, without touching any real installation.
    write(origin / "docs/install.sh", 'test "$1" = --rebuild && test -f build/ready && echo ok > build/installed\n')
    write(origin / "docs/install.ps1", 'param([switch]$Rebuild)\nif (!$Rebuild -or !(Test-Path build/ready)) { exit 1 }\nSet-Content build/installed ok\n')
    write(origin / "engine/render.blood", "second\n")
    git("add", ".")
    git("commit", "-qm", "second")
    source = install / "engine/render.blood"
    check("Update available" in run("--check") and source.read_text() == "first\n", "check changed files")
    revision = run("--window", "check").strip()
    check(len(revision) in (40, 64) and source.read_text() == "first\n", "bad window check")
    check("revision changed" in run("--window", "stale", code=1), "installed an unconfirmed revision")
    check("use retake update" in run("--song", str(song), code=1), "accepted song arguments")
    write(source, "local edit\n")
    check("fast-forward" in run(code=1) and source.read_text() == "local edit\n", "lost local edit")
    git("-C", str(install), "restore", "engine/render.blood")
    check("build failed" in run(code=1) and source.read_text() == "second\n", "build failure not reported")
    (install / "build/ready").touch()
    run("--window", revision)
    check(not run("--window", "check").strip(), "window offered the installed revision")
    check((install / "build/installed").exists() and song.read_text() == "mine\n", "retry or song preservation")
    check("up to date" in run("--check"), "wrong status after update")
    git("-C", str(install), "commit", "-qm", "local commit", "--allow-empty")
    git("commit", "-qm", "remote commit", "--allow-empty")
    check("local commits" in run(code=1), "updated a diverged checkout")


def new_song(c):
    """From a name to playable audio. Scaffolding cannot grant trust or replace a song."""
    c.install_window()
    made = sh([c.cli, "new", "First Flight"], env=c.env)
    check(made.returncode == 0, made.stdout + made.stderr)
    c.song = os.path.join(c.root, "songs", "first-flight")
    original = c.sources()
    check(c.load("song.json")["name"] == "First Flight", made.stdout)
    again = sh([c.cli, "new", "First Flight"], env=c.env)
    check(again.returncode == 1 and c.sources() == original, "duplicate new changed a song")
    check("not trusted" in c.retake("open", code=1), "new granted trust")
    c.retake("trust")
    write(c.path(".retake/restart_once"), "restart")
    c.retake("open")
    check(not os.path.exists(c.path(".retake/restart_once")), "window did not request a restart")
    check(c.takes() == ["001"] and current_take(c) == 1, c.takes())
    for lane in ["keys", "bass"]:
        audio = samples(c.path("cache/001", lane + ".f32"))
        check(len(audio) > 96000 and max(map(abs, audio)) > 0.001, "silent starter " + lane)
    check(os.path.samefile(read(c.path(".retake/opened")).decode(), c.song), "wrong window path")

    # Switching to concert instruments must build from just the installed Blood sources.
    physical = os.path.join(c.root, "physical")
    os.mkdir(physical)
    for name in os.listdir(os.path.join(ROOT, "physical")):
        if name.endswith(".blood") and not name.endswith("_tests.blood"):
            shutil.copyfile(os.path.join(ROOT, "physical", name), os.path.join(physical, name))
    c.edit("song.json", "rt_epiano", "rt_grand_piano")
    c.edit("song.json", "rt_moog_bass", "rt_tuba")
    c.retake("open")
    check(current_take(c) == 2, c.takes())
    for lane in ["keys", "bass"]:
        audio = samples(c.path("cache/002", lane + ".f32"))
        check(max(map(abs, audio)) > 0.001, "silent concert instrument " + lane)
        check(audio != samples(c.path("cache/001", lane + ".f32")), "old audio reused for " + lane)


SCENARIOS = {"instrument_patches": instrument_patches, "portable_takes": portable_takes, "track_restore": track_restore, "update": update, "new_song": new_song, "replay_cache": replay_cache, "scope_in_work": scope_in_work, "scope_wider": scope_wider, "scope_hand_between": scope_hand_between,
             "scope_narrower": scope_narrower, "scope_newer_change": scope_newer_change, "flow": flow, "held": held, "compile_error": compile_error,
             "bad_takes": bad_takes, "killed": killed, "safety": safety,
             "open": open_scenario, "live": live, "exact": exact, "reach": reach, "reach_scope": reach_scope,
             "reach_undo": reach_undo, "reach60": reach60}
SCENARIOS.update(hand_scenarios.SCENARIOS)


def main():
    names = sys.argv[1:] or list(SCENARIOS)
    base = os.path.realpath(tempfile.mkdtemp(prefix="retake-e2e-"))
    start = time.time()
    failed = []
    try:
        template = make_template(base)
        print(f"built the tool in {time.time() - start:.1f} s", flush=True)

        def run(name):
            c = Copy(base, template, name)
            began = time.time()
            try:
                SCENARIOS[name](c)
                return name, None, time.time() - began, c.times
            except Exception:
                return name, traceback.format_exc(), time.time() - began, c.times
            finally:
                shutil.rmtree(c.root, ignore_errors=True)  # a render is large

        # Each scenario starts its own parallel release builds. Bound the number
        # in flight so the compiler has room to finish on small CI runners.
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            for name, error, took, times in pool.map(run, names):
                print(f"{'FAIL' if error else 'ok  '}  {name}  {took:.1f} s", flush=True)
                if name == "flow":
                    for verb, t in times.items():
                        print("      " + verb, " ".join(f"{x:.2f}" for x in t))
                if error:
                    failed.append(name)
                    print(error)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"{len(names) - len(failed)} passed, {len(failed)} failed, {time.time() - start:.1f} s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
