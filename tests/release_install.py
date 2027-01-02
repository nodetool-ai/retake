"""Install a local release through the public installer, with isolated settings."""
import functools
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

from smoke import first_start

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from package_desktop import EXE, target, verify_install


def main():
    name = f"Retake-{target()}" + (".zip" if EXE else ".tar.gz")
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        web = tmp / "web"
        web.mkdir()
        archive = web / name
        shutil.copyfile(ROOT / "build/desktop" / name, archive)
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
            verify_install(install, tmp, first_start)


if __name__ == "__main__":
    main()
