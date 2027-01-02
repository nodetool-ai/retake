"""Bundle the tested desktop pair and its song compiler inputs. Never scan user projects."""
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
# Include the desktop source and its licenses. Retake compiles song-specific
# renderers next to the executable, so distributing just two binaries fails.
SOURCE = [
    "LICENSE", "licenses", "README.md", "SKILL.md", "references",
    "workspace.blood", "package.lock", "app", "cli", "song", "engine",
    "mixer", "physical", "instruments", "audition", "checks", "webclap",
    "tools/sounds_lock.py", "tests/how-low", "songs/how-low-60s", "songs/nodetool-showcase",
    "songs/fablesynth-showcase", "docs/install.sh", "docs/install.ps1",
]


def target():
    system = {"Darwin": "macos", "Windows": "windows", "Linux": "linux"}[platform.system()]
    cpu = {"aarch64": "arm64", "arm64": "arm64", "x86_64": "x64", "amd64": "x64"}[platform.machine().lower()]
    return f"{system}-{cpu}"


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
            "Song rendering requires Blood 0.0.29 and the platform tools in README.md.\n"
            "Run blood pkg fetch here before first use. Linux also requires libwgpu_native.\n"
            "Run build/retake open songs/how-low-60s to open the bundled example.\n"
            "Keep your projects when upgrading. Extract new versions into separate folders.\n",
            encoding="utf-8")
        env = dict(os.environ, RETAKE_HOME=str(Path(tmp) / "prefs"), RETAKE_BACKGROUND="1",
                   RETAKE_AUDIO="null", RETAKE_MIDI="null")
        # Validate layout and the actual shipped CLI, without modifying the archive.
        archive = Path(shutil.make_archive(str(out / stem), "zip" if windows else "gztar", tmp, "Retake"))
        check = Path(tmp) / "extracted"
        shutil.unpack_archive(archive, check)
        app = check / "Retake"
        cli = app / "build" / ("retake.exe" if windows else "retake")
        subprocess.run([str(cli), "new", "Package Check"], cwd=app, env=env, check=True)
        for rel in ("projects/package-check/song.json", "songs/how-low-60s/song.json",
                    "instruments/package.blood", "package.lock", "engine/render.blood"):
            if not (app / rel).is_file():
                raise RuntimeError(f"Missing package file: {rel}")
        notes = Path(tmp) / "notes"
        subprocess.run([str(cli), "prepare", "songs/how-low-60s", "lead", "rt_moog_lead",
                        str(notes), "60"], cwd=app, env=env, check=True, timeout=360)
        if not (notes / "60.f32").stat().st_size:
            raise RuntimeError("The packaged song renderer returned no audio")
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
