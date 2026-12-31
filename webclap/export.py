"""Package only the public instrument sources and generated WebCLAP files."""

import re
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

output = Path("build/webclap")
source = output / "Retake-source.zip"


def add(archive, name, data):
    # Stable timestamps and executable linker scripts, independent of umask.
    entry = ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
    archive.writestr(entry, data, compress_type=ZIP_DEFLATED)


def sources():
    # Minimal standalone Blood workspace. Do not copy songs, native app
    # dependencies, the user's other projects, or installed npm packages.
    workspace = b'Workspace { members: ["song", "engine", "physical", "instruments", "webclap"], toolchain: "0.0.25" }\n'
    patterns = [
        "Makefile", "LICENSE", "licenses/Cremona-AGPL-3.0.txt",
        "song/package.blood", "song/audio.blood",
        "engine/package.blood", "engine/dsp.blood", "engine/voice.blood",
        "engine/rng.blood", "engine/strike.blood",
        "physical/*.blood", "physical/README.md",
        "instruments/package.blood", "instruments/common.blood",
        "instruments/chimerax*.blood", "instruments/cremona*.blood",
        "webclap/*.blood", "webclap/*.sh", "webclap/*.c", "webclap/*.h",
        "webclap/models.inc", "webclap/export.py", "webclap/README.md",
        "webclap/package*.json", "webclap/demo/*.mjs", "webclap/demo/*.html",
        "webclap/test/*.cjs", "webclap/test/*.mjs", "webclap/vendor/**/*",
        "docs/webclap/keyboard.css", "docs/webclap/keyboard.js",
    ]
    with ZipFile(source, "w") as archive:
        add(archive, "Retake-source/workspace.blood", workspace)
        add(archive, "Retake-source/package.lock", b"Lock {\n  deps: []\n}\n")
        for pattern in patterns:
            for path in sorted(Path().glob(pattern)):
                if not path.is_file() or path.name == "render.blood":
                    continue
                if path.match("*_tests.blood") and path.parent.name != "webclap":
                    continue
                add(archive, "Retake-source/" + path.as_posix(), path.read_bytes())
    print(f"Built {source}")


def bundle():
    destination = output.parent / "Retake-WebCLAP.zip"
    ids = re.findall(r'^MODEL\("([a-z0-9-]+)"', Path("webclap/models.inc").read_text(), re.M)
    (output / "README.md").write_bytes(Path("webclap/README.md").read_bytes())
    files = ["Retake.wclap", "README.md", "LICENSES.txt", source.name, "Audition.html"]
    files.extend(f"individual/Retake-{slug}.wclap" for slug in ids)
    with ZipFile(destination, "w") as archive:
        for name in files:
            add(archive, "Retake-WebCLAP/" + name, (output / name).read_bytes())
    print(f"Built {destination}")


if __name__ == "__main__":
    {"source": sources, "bundle": bundle}[sys.argv[1]]()
