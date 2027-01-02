"""Package the desktop, renderers and optional extension sources from a clean revision."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# Source remains available for instrument extensions and their license notices.
SOURCE = [
    "LICENSE", "licenses", "README.md", "SKILL.md", "AGENTS.md", "references",
    "workspace.blood", "package.lock", "app", "cli", "song", "engine",
    "mixer", "physical", "instruments", "audition", "checks", "webclap",
    "tools/sounds_lock.py", "tests/how-low", "songs/how-low-60s", "songs/nodetool-showcase",
    "songs/fablesynth-showcase", "docs/install.sh", "docs/install.ps1",
]


def target():
    system = {"Darwin": "macos", "Windows": "windows", "Linux": "linux"}[platform.system()]
    cpu = {"aarch64": "arm64", "arm64": "arm64", "x86_64": "x64", "amd64": "x64"}[platform.machine().lower()]
    return f"{system}-{cpu}"


EXE = ".exe" if os.name == "nt" else ""
EXAMPLES = ("how-low-60s", "nodetool-showcase", "fablesynth-showcase")


def archive_name():
    return f"Retake-{target()}" + (".zip" if EXE else ".tar.gz")


def build_renderers(folder, env):
    """Compile from the archived inputs, never a developer's working song."""
    cli = folder / "build" / ("retake" + EXE)
    def run(*args):
        return subprocess.run([cli, *args], cwd=folder, env=env, text=True,
                              stdout=subprocess.PIPE, check=True, timeout=420).stdout.strip()

    run("new", "Starter")
    # Reuse a single short scratch path and compiler database across all kits.
    scratch = folder / "projects" / "starter"
    run("trust", scratch)
    for name in ("starter", *EXAMPLES):
        dest = folder / "build" / "renderers" / name
        dest.mkdir(parents=True)
        if name != "starter":
            song = folder / "songs" / name
            shutil.copy2(song / "song.json", scratch)
            shutil.rmtree(scratch / "instruments")
            shutil.copytree(song / "instruments", scratch / "instruments")
            shutil.copytree(song / "instruments", dest / "instruments")
        print("Building renderer", name, flush=True)
        built = Path(run("precompile", scratch))
        shutil.copy2(built, dest / ("render" + EXE))
    shutil.rmtree(folder / "projects")
    shutil.rmtree(folder / "build" / "work")
    if platform.system() == "Linux":
        # Load the pinned GPU runtime next to the window binary on a clean host.
        app = folder / "build" / "retake-app"
        shutil.copy2("/usr/local/lib/libwgpu_native.so", app.parent)
        needed = subprocess.check_output(["patchelf", "--print-needed", app], text=True)
        for lib in needed.splitlines():
            if lib.endswith("/libwgpu_native.so"):
                subprocess.run(["patchelf", "--replace-needed", lib, "libwgpu_native.so", app], check=True)
        subprocess.run(["patchelf", "--set-rpath", "$ORIGIN", app], check=True)
        deps = subprocess.check_output(["ldd", app], text=True)
        if "not found" in deps or ("libwgpu_native" in deps and str(app.parent / "libwgpu_native.so") not in deps):
            raise RuntimeError(deps)


def verify_install(app, tmp, exercise=None):
    """Exercise extracted release files with no toolchain or shared caches."""
    home = tmp / "empty-home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(home),
               RETAKE_HOME=str(home / "prefs"), RETAKE_BACKGROUND="1", RETAKE_AUDIO="null",
               RETAKE_MIDI="null", PATH=os.environ.get("SystemRoot", "") + r"\System32" if EXE else "/usr/bin:/bin")
    cli = app / "build" / ("retake" + EXE)
    def run(*args):
        subprocess.run([cli, *args], cwd=app, env=env, check=True, timeout=180)
    run("new", "Package Check")
    starter = app / "projects/package-check"
    for name, lane in zip(("starter", *EXAMPLES), ("keys", "lead", "keys", "lead")):
        song = starter if name == "starter" else app / "songs" / name
        run("trust", song)
        notes = tmp / ("notes-" + name)
        run("prepare", song, lane, "rt_moog_lead", notes, "60")
        if not any((notes / "60.f32").read_bytes()):
            raise RuntimeError("The packaged renderer returned no audio for " + name)
    # Verify a full take with simultaneous physical and blood-sound instruments.
    score = starter / "song.json"
    score.write_text(score.read_text().replace("rt_epiano", "rt_violin")
                     .replace("rt_moog_bass", "rt_bs_close_grand"), encoding="utf-8")
    renderer = app / "build/renderers/starter" / ("render" + EXE)
    subprocess.run([renderer, starter, tmp / "mix"], cwd=app, env=env, check=True, timeout=180)
    if not (tmp / "mix/render.json").is_file() or (app / "build/work").exists():
        raise RuntimeError("Missing compiled take or unexpected compiler invocation")
    subprocess.run([app / "build" / ("retake-app" + EXE), "--probe-instruments"],
                   cwd=app, env=env, check=True, timeout=120)
    if exercise:
        exercise(app, starter, env, tmp)
        if list((app / "build/work").glob("*/.db")):
            raise RuntimeError("The installed app invoked the compiler")
    # A changed band must never silently use the stock binary.
    (starter / "instruments/extra.blood").write_text("invalid custom code\n")
    reject = subprocess.run([cli, "prepare", starter, "keys", "rt_violin", tmp / "reject", "60"],
                            cwd=app, env=env, capture_output=True, timeout=60)
    if not reject.returncode or not list((app / "build/work").glob("*/.db")):
        raise RuntimeError("Custom code was ignored")


def package():
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    out = ROOT / "build" / "desktop"
    out.mkdir(parents=True, exist_ok=True)
    windows = os.name == "nt"
    stem = f"Retake-{target()}"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "Retake"
        folder.mkdir()
        # Read committed bytes even when smoke tests have written files locally.
        data = subprocess.check_output(["git", "archive", "--format=zip", revision, "--", *SOURCE], cwd=ROOT)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(folder)
        (folder / "build").mkdir()
        for name in ("retake", "retake-app"):
            binary = ROOT / "build" / (name + (".exe" if windows else ""))
            shutil.copy2(binary, folder / "build" / binary.name)
        (folder / "REVISION").write_text(revision + "\n", encoding="ascii")
        (folder / "START.txt").write_text(
            "Extract the complete folder into a writable location.\n"
            "Built-in sounds and bundled examples need no compiler.\n"
            "For custom instrument code see README.md.\n"
            "Run build/retake open songs/how-low-60s to open the bundled example.\n"
            "Keep your projects when upgrading. Extract new versions into separate folders.\n",
            encoding="utf-8")
        env = dict(os.environ, RETAKE_HOME=str(Path(tmp) / "prefs"), RETAKE_BACKGROUND="1",
                   RETAKE_AUDIO="null", RETAKE_MIDI="null")
        build_renderers(folder, dict(env, BLOOD_CPU="generic"))
        # Validate layout and the actual shipped CLI, without modifying the archive.
        archive = Path(shutil.make_archive(str(out / stem), "zip" if windows else "gztar", tmp, "Retake"))
        check = Path(tmp) / "extracted"
        shutil.unpack_archive(archive, check)
        app = check / "Retake"
        verify_install(app, Path(tmp))
        print(archive)


def checksums(directory):
    expected = {"Retake-windows-x64.zip", "Retake-macos-arm64.tar.gz",
                "Retake-linux-arm64.tar.gz", "Retake-linux-x64.tar.gz"}
    files = {path.name for path in directory.iterdir() if path.name != "SHA256SUMS"}
    if files != expected:
        raise ValueError(f"Unexpected or missing artifacts: {files ^ expected}")
    with (directory / "SHA256SUMS").open("w", encoding="ascii", newline="\n") as out:
        for name in sorted(files):
            digest = hashlib.sha256((directory / name).read_bytes()).hexdigest()
            out.write(f"{digest}  {name}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checksums", type=Path)
    args = parser.parse_args()
    if args.checksums:
        checksums(args.checksums)
    else:
        package()
