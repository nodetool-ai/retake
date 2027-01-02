"""Install a local release through the public installer, with isolated settings."""
import functools
import hashlib
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

from smoke import check, first_start, interact, play

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from package_desktop import archive_name, EXE, verify_install


def exercise(install, starter, env, tmp):
    """Use only the binaries and example data delivered in the archive."""
    cli = str(install / "build" / ("retake" + EXE))
    app = str(install / "build" / ("retake-app" + EXE))
    first_start(str(starter), env, cli)
    score = starter / "song.json"
    model = json.loads(score.read_bytes())
    pattern = next(p for p in model["patterns"] if p["lane"] == "keys")
    pattern["notes"][0]["pitch"] = "D5"
    score.write_text(json.dumps(model), encoding="utf-8")
    first_start(str(starter), env, cli, take=2)
    check((starter / "takes/current").read_text().strip() == "2",
          "reopening the edited project selected a new take")

    def stem(take, lane):
        return hashlib.sha256((starter / f"cache/{take:03d}/{lane}.f32").read_bytes()).digest()

    check(stem(1, "keys") != stem(2, "keys") and stem(1, "bass") == stem(2, "bass"),
          "the edit changed only the intended audio")
    original = stem(1, "keys")
    shutil.rmtree(starter / "cache/001")
    subprocess.run([cli, "rebuild", starter, "1"], env=env, cwd=install, check=True, timeout=180)
    check(stem(1, "keys") == original and (starter / "takes/current").read_text().strip() == "2",
          "the release rebuilt the old take without replacing the edit")

    song = str(install / "songs/how-low-60s")
    first_start(song, env, cli)
    if sys.platform == "darwin":
        (Path(env["RETAKE_HOME"]) / "settings.json").write_text('{"buffer_frames":512}')
    play(tmp, song, env, app)
    interact(tmp, song, env, app, cli)


def main():
    name = archive_name()
    source = ROOT / "build/desktop" / name
    if sys.argv[1:] == ["--verify-checksum"]:
        lines = (source.parent / "SHA256SUMS").read_text().splitlines()
        expected = hashlib.sha256(source.read_bytes()).hexdigest() + "  " + name
        check([line for line in lines if line.endswith("  " + name)] == [expected],
              "published checksum matches " + name)
        return
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        web = tmp / "web"
        web.mkdir()
        archive = web / name
        shutil.copyfile(source, archive)
        checksum = web / "SHA256SUMS"
        handler = functools.partial(SimpleHTTPRequestHandler, directory=str(web))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            home = tmp / "home"
            home.mkdir()
            install = home / "Retake Desktop"
            env = dict(os.environ, HOME=str(home), RETAKE_DIR=str(install), RETAKE_INSTALL="binary",
                       RETAKE_RELEASE_URL=f"http://127.0.0.1:{server.server_port}")
            cmd = (["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    ROOT / "docs/install.ps1", "-NoLink"] if EXE else ["sh", ROOT / "docs/install.sh"])
            def rejected(reason):
                result = subprocess.run(cmd, env=env, cwd=tmp, capture_output=True, timeout=180)
                if result.returncode == 0 or reason not in result.stderr.lower():
                    raise RuntimeError(result.stderr.decode(errors="replace"))

            checksum.write_text("0" * 64 + "  " + name + "\n")
            rejected(b"checksum")
            if install.exists():
                raise RuntimeError("Bad download installed")
            checksum.write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + name + "\n")
            subprocess.run(cmd, env=env, cwd=tmp, check=True, timeout=300)
            server.shutdown()
            rejected(b"already exists")
            if not EXE and (home / ".agents/skills/retake").resolve() != install.resolve():
                raise RuntimeError("Agent skill link missing")
            verify_install(install, tmp, exercise)


if __name__ == "__main__":
    main()
